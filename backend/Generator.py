from typing import TypedDict, Dict, List, Annotated, Union, Literal
from langgraph.constants import START, END
from langgraph.graph import add_messages, StateGraph
import json
from EnvironmentService import EnvironmentService
from langchain_core.messages import HumanMessage, BaseMessage, ToolMessage
import re
from RetrieverTools import (find_class, find_method_definition, find_variable_definition, find_method_calls,
                            find_method_usages, fuzzy_search, search_similarity_test_class, graph_retriever)
from PromptTemplate import Generator_Init_State_Template, Execution_Review_Template, \
    Generator_Init_State_with_Function_Information_Template, Generator_Update_Init_State_Template, \
    Generator_Update_Init_State_with_Function_Information_Template
from langgraph.pregel import RetryPolicy
from langchain.tools.render import render_text_description
from Config import *
from Utils import extract_code, extract_json

if Limit_Retrieve_Test_Case:
    tools = [find_class,
             find_method_definition,
             find_variable_definition,
             find_method_calls,
             find_method_usages,
             fuzzy_search]
else:
    tools = [find_class,
             find_method_definition,
             find_variable_definition,
             find_method_calls,
             find_method_usages,
             fuzzy_search,
             search_similarity_test_class]
# tool_node = ToolNode(tools)

if Enable_Native_Function_Call:
    llm_with_tools = llm.bind_tools(tools)
else:
    llm_with_tools = llm
    rendered_tools = render_text_description(tools)


class GeneratorState(TypedDict):
    envServer: EnvironmentService
    feedback_times: int
    max_feedback_times: int
    find_bug: bool
    bug_report: str
    package_name: str
    method_code: str
    method_signature: str
    class_name: str
    full_method_name: str
    start_line: int
    end_line: int
    method_summary: str
    requirement: Dict
    test_case: str
    test_class_name: str
    compile_result: bool
    execute_result: bool
    test_result: str
    test_report: str
    coverage_report: str
    mutation_report: str
    messages: Annotated[List[Union[dict, BaseMessage]], add_messages]
    log_message: list
    generate_or_evaluation: Literal["generation", "evaluation"]


def generator_init_state(state: GeneratorState):
    requirement = state["requirement"]
    requirement.pop("test_case", None)
    test_class_name = ""
    if state["test_case"] == "":

        prompt_information = {
            "class_name": state["class_name"],
            "package_name": state["package_name"],
            "method_signature": state["method_signature"],
            "method_summary": state["method_summary"],
            "test_specification": json.dumps(requirement, indent=4),
        }
        if Enable_Native_Function_Call:
            init_prompt = Generator_Init_State_Template.invoke(prompt_information)
        else:
            prompt_information["rendered_tools"] = rendered_tools
            init_prompt = Generator_Init_State_with_Function_Information_Template.invoke(prompt_information)
    else:
        class_pattern = r'public class\s+(\w+)\s*(?:\{|\s+extends|\s+implements|$)'
        matches = re.findall(class_pattern, state["test_case"])
        test_class_name = matches[0]
        prompt_information = {
            "class_name": state["class_name"],
            "package_name": state["package_name"],
            "method_signature": state["method_signature"],
            "method_summary": state["method_summary"],
            "test_specification": json.dumps(requirement, indent=4),
            "test_case": state["test_case"],
        }
        if Enable_Native_Function_Call:
            init_prompt = Generator_Update_Init_State_Template.invoke(prompt_information)
        else:
            prompt_information["rendered_tools"] = rendered_tools
            init_prompt = Generator_Update_Init_State_with_Function_Information_Template.invoke(prompt_information)
    valid_prompt = init_prompt.to_messages()
    return {"messages": valid_prompt, "feedback_times": 0, "max_feedback_times": 3, "find_bug": False,
            "log_message": [], "compile_result": False, "execute_result": False, "test_case": None,
            "test_class_name": test_class_name, "bug_report": "",}


def testMethodGenerator(state: GeneratorState):
    result = llm_with_tools.invoke(state["messages"])
    tools_by_name = {tool.name: tool for tool in tools}
    state["messages"].append(result)
    log = []
    try_times = 0
    max_try_times = 3
    while try_times < max_try_times:
        if Enable_Native_Function_Call and result.tool_calls:
            for tool_call in result.tool_calls:
                if tool_call["name"] not in tools_by_name:
                    feedback = HumanMessage(
                        f"Tool {tool_call['name']} not found. please check the tool name and try again."
                        f"Available tools are: {', '.join(tools_by_name.keys())}"
                    )
                    state["messages"].append(feedback)
                    log.append(result)
                    log.append(feedback)
                    result = llm_with_tools.invoke(state["messages"])
                    state["messages"].append(result)
                    try_times += 1
                    continue
            break
        elif not Enable_Native_Function_Call:
            expected_schema = {"name": str, "arguments": dict}
            ret, intention = extract_json(result.content, expected_schema)
            check_result = False
            if type(ret) is list:
                for r in ret:
                    if r["name"] not in tools_by_name:
                        break
                check_result = True
            if intention and not check_result:
                feedback = HumanMessage(
                    "If you want to use tools, please specify the tool name and arguments in the JSON format. "
                    "For example, ```json\n{'name': 'find_class', 'arguments': {'class_name': 'Test'}}\n```"
                    "Available tools are: " + ', '.join(tools_by_name.keys()) + "."
                                                                                "Please try again."
                )
                state["messages"].append(feedback)
                log.append(result)
                log.append(feedback)
                result = llm_with_tools.invoke(state["messages"])
                state["messages"].append(result)
                try_times += 1
                continue
            break
        else:
            break

    return {"messages": [result], "log_message": log}


def call_tool(state: GeneratorState):
    tools_by_name = {tool.name: tool for tool in tools}
    messages = state["messages"]
    last_message = messages[-1]
    output_messages = []
    if Enable_Native_Function_Call:
        for tool_call in last_message.tool_calls:
            try:
                if tool_call["name"] == "search_similarity_test_class":
                    tool_result = tools_by_name[tool_call["name"]].invoke(state["test_class_name"])
                else:
                    tool_result = tools_by_name[tool_call["name"]].invoke(tool_call["args"])
                output_messages.append(
                    ToolMessage(
                        content=json.dumps(tool_result),
                        name=tool_call["name"],
                        tool_call_id=tool_call["id"],
                    )
                )
            except Exception as e:
                # Return the error if the tool call fails
                output_messages.append(
                    ToolMessage(
                        content=f"error: {e}",
                        name=tool_call["name"],
                        tool_call_id=tool_call["id"],
                        additional_kwargs={"error": e},
                    )
                )
    else:
        expected_schema = {"name": str, "arguments": dict}
        results, intention = extract_json(last_message.content, expected_schema)
        assert results, "Tool call not found. Generally it is impossible to reach here."
        for tool_call in results:
            try:
                if tool_call["name"] == "search_similarity_test_class":
                    tool_result = tools_by_name[tool_call["name"]].invoke(state["test_class_name"])
                else:
                    tool_result = tools_by_name[tool_call["name"]].invoke(tool_call["arguments"])
                output_messages.append(
                    HumanMessage(
                        f"Tool call: {tool_call['name']}, arguments: {tool_call['arguments']}, result: {json.dumps(tool_result)}"
                    )
                )
            except Exception as e:
                # Return the error if the tool call fails
                output_messages.append(
                    HumanMessage(
                        f"Tool call: {tool_call['name']}, arguments: {tool_call['arguments']}, error: {e}"
                    )
                )
    return {"messages": output_messages}


def generatorChecker(state: GeneratorState):
    messages = state["messages"]
    last_message = messages[-1]
    if Enable_Native_Function_Call:
        if last_message.tool_calls:
            return "tools"
        return "codeExtractor"
    else:
        expected_schema = {"name": str, "arguments": dict}
        result, intention = extract_json(last_message.content, expected_schema)
        if result:
            return "tools"
        return "codeExtractor"


def codeExtractor(state: GeneratorState):
    envServer = state["envServer"]
    last_message = state["messages"][-1]
    test_case = extract_code(last_message.content)
    if not test_case:
        return {"messages": [HumanMessage(
            "Have you fully understood the tested method along with its contextual dependencies? \n"
            "If yes, please proceed to generate the JUnit test case in a Markdown code block (```java ```). \n"
            "If not, continue analyzing and searching for relevant context and dependencies until you are ready."
        )]}
    if "import" not in test_case or "class" not in test_case:
        return {"messages": [HumanMessage(
            "The test case is not runnable. Make sure it includes the necessary package, import sentence and class definitions")]}
    class_pattern = r'public class\s+(\w+)\s*(?:\{|\s+extends|\s+implements|$)'
    matches = re.findall(class_pattern, test_case)
    test_class_name = matches[0]
    return {"test_case": envServer.simple_fix(test_case), "test_class_name": test_class_name}


def extractChecker(state: GeneratorState):
    test_case = state["test_case"]
    if test_case:
        return "compilation"
    return "testMethodGenerator"


def compilation(state: GeneratorState):
    envServer = state["envServer"]
    assert (state["test_case"] is not None)
    result = envServer.run_compile_test(state["test_case"], state["test_class_name"])
    compile_result = True if result["result"] == "Success" else False
    return {"test_result": result["result"], "test_report": str(result["output"]), "compile_result": compile_result}


def compilationChecker(state: GeneratorState):
    if state["test_result"] == "Success":
        return "execution"
    return "feedbackIteration"


def execution(state: GeneratorState):
    envServer = state["envServer"]
    assert (state["test_case"] is not None)
    result = envServer.run_execute_test(state["test_case"], state["test_class_name"])
    execute_result = True if result["result"] == "Success" else False
    return {"test_result": result["result"], "test_report": str(result["output"]), "execute_result": execute_result}


def executionChecker(state: GeneratorState):
    if state["test_result"] == "Success":
        return "reportGenerator"
    return "executionReview"


def feedbackIteration(state: GeneratorState):
    test_result = state["test_result"]
    test_report = state["test_report"]
    if test_result == "Syntax Error":
        return {"feedback_times": state["feedback_times"] + 1,
                "messages": [HumanMessage("The test case contains syntax errors. Please fix the errors and try again."
                                          "You can use tools to help you find and fix the errors."
                                          f"tools: {', '.join([tool.name for tool in tools])}"
                                          "The error message is as follows: \n" + test_report)]}
    elif test_result == "Compile Error":
        return {"feedback_times": state["feedback_times"] + 1,
                "messages": [HumanMessage("The test case failed to compile. Please fix the errors and try again."
                                          "You can use tools to help you find and fix the errors."
                                          f"tools: {', '.join([tool.name for tool in tools])}"
                                          "The error message is as follows: \n" + test_report)]}
    elif test_result == "Execute Error":
        return {"feedback_times": state["feedback_times"] + 1,
                "messages": [HumanMessage("The test case failed to execute. Please fix the errors and try again."
                                          "You can use tools to help you find and fix the errors."
                                          f"tools: {', '.join([tool.name for tool in tools])}"
                                          "The error message is as follows: \n" + test_report)]}


def feedbackIterationChecker(state: GeneratorState):
    feedback_times = state["feedback_times"]
    max_feedback_times = state["max_feedback_times"]
    if feedback_times < max_feedback_times:
        return "testMethodGenerator"
    return "reportGenerator"


def executionReview(state: GeneratorState):

    def extract_review(content: str):
        match = re.search(r'```json(.*?)```', content, re.DOTALL)
        return json.loads(match.group(1)) if match else None

    assert state["test_result"] == "Execute Error"
    execution_report = state["test_report"]
    prompt = Execution_Review_Template.invoke({"execution_report": execution_report,
                                               "test_specification": json.dumps(state["requirement"], indent=4)})
    valid_prompt = prompt.to_messages()
    result = llm.invoke(valid_prompt)
    review = extract_review(result.content)
    if review is None:
        raise ValueError("Invalid review result.")
    if review["issue"] == "method_bug":
        find_bug = True
    elif review["issue"] == "test_case_error":
        find_bug = False
    else:
        find_bug = False
    valid_prompt.append(result)
    return {"messages": valid_prompt, "find_bug": find_bug, "bug_report": review}


def reviewChecker(state: GeneratorState):
    find_bug = state["find_bug"]
    if find_bug:
        return "reportGenerator"
    return "feedbackIteration"


def reportGenerator(state: GeneratorState):
    test_case = state["test_case"]
    return {"test_case": test_case}


def coverage_report(state: GeneratorState):
    envServer = state["envServer"]
    if not state["compile_result"]:
        ret = {"result": "Compile Error", "output": "Compile Error"}
        return {"coverage_report": ret}
    full_class_name = state["full_method_name"].rsplit('.', 1)[0]
    result = envServer.run_coverage_test(state["test_case"], state["test_class_name"], state["package_name"],
                                         full_class_name, state["method_signature"], state["start_line"],
                                         state["end_line"])
    return {"coverage_report": result}


def mutation_report(state: GeneratorState):
    envServer = state["envServer"]
    if not state["execute_result"] or state["test_result"] == "Compile Error":
        ret = {"result": "Execute Error", "output": "Execute Error"}
        return {"mutation_report": ret}
    class_name = state["full_method_name"].rsplit('.', 2)[-2]
    # parent_class_name = class_name.replace("$", "\$")
    result = envServer.run_mutation_test(state["package_name"], class_name, state["test_case"],
                                         state["test_class_name"],
                                         state["start_line"], state["end_line"])
    return {"mutation_report": result}


def add_testcase_to_CKG(state: GeneratorState):
    if state["generate_or_evaluation"] == "evaluation":
        return {"messages": [HumanMessage("Evaluation mode, no need to add test case to CKG.")]}
    envServer = state["envServer"]
    test_case = state["test_case"]
    test_class_name = "_" + str(envServer.number) + "_" + state["test_class_name"]
    envServer.number += 1
    test_case = test_case.replace(state["test_class_name"], test_class_name)
    ret = envServer.add_test_to_CKG(test_case, test_class_name)
    if ret["result"] == "Error":
        return {"messages": [HumanMessage("Failed to add test case to CKG.")]}
    focal_clazz_name = state["class_name"]
    focal_method_fq_name = state["full_method_name"]
    index = focal_method_fq_name.find(focal_clazz_name)
    if index != -1:
        focal_clazz_fq_name = focal_method_fq_name[:index + len(focal_clazz_name)]
    else:
        focal_clazz_fq_name = focal_clazz_name
    find_bug = state["find_bug"]
    bug_report = state["bug_report"]
    method_signature = state["method_signature"]
    requirement = state["requirement"]
    test_report = state["test_result"]  # "Success" or "Execute Error" or "Compile Error" or "Syntax Error"
    coverage_rate = state["coverage_report"]["output"]["line_coverage"] if state["coverage_report"][
                                                                               "result"] == "Success" else "0"
    coverage_lines = state["coverage_report"]["output"]["covered_lines"] if state["coverage_report"][
                                                                                "result"] == "Success" else []
    mutation_score = state["mutation_report"]["output"]["mutation_score"] if state["mutation_report"][
                                                                                 "result"] == "Success" else "0"
    mutants = state["mutation_report"]["output"]["filtered_mutations"] if state["mutation_report"][
                                                                              "result"] == "Success" else {}
    result = graph_retriever.update_test_class(test_class_name, focal_clazz_fq_name, focal_method_fq_name,
                                               method_signature,
                                               test_report, coverage_rate, coverage_lines, mutation_score,
                                               json.dumps(mutants),
                                               find_bug, json.dumps(bug_report), json.dumps(requirement))
    return {"messages": [HumanMessage("Test case added to CKG successfully.")], "test_case": test_case,
            "test_class_name": test_class_name}


##########################################################################
##########################################################################


generator_graph = StateGraph(GeneratorState)

generator_graph.add_node("init", generator_init_state)
generator_graph.add_node("testMethodGenerator", testMethodGenerator,
                         retry=RetryPolicy(max_attempts=3, retry_on=ValueError))
generator_graph.add_node("tools", call_tool)
generator_graph.add_node("codeExtractor", codeExtractor)
generator_graph.add_node("compilation", compilation)
generator_graph.add_node("execution", execution)
generator_graph.add_node("feedbackIteration", feedbackIteration)
generator_graph.add_node("reportGenerator", reportGenerator)
generator_graph.add_node("coverageReport", coverage_report)
generator_graph.add_node("mutationReport", mutation_report)
generator_graph.add_node("executionReview", executionReview, retry=RetryPolicy(max_attempts=3, retry_on=ValueError))
generator_graph.add_node("addTestCaseToCKG", add_testcase_to_CKG)

generator_graph.add_edge(START, "init")
generator_graph.add_edge("init", "testMethodGenerator")
generator_graph.add_conditional_edges("testMethodGenerator", generatorChecker,
                                      {"tools": "tools", "codeExtractor": "codeExtractor"})
generator_graph.add_edge("tools", "testMethodGenerator")
generator_graph.add_conditional_edges("codeExtractor", extractChecker,
                                      {"testMethodGenerator": "testMethodGenerator",
                                       "compilation": "compilation"})
generator_graph.add_conditional_edges("compilation", compilationChecker,
                                      {"execution": "execution", "feedbackIteration": "feedbackIteration"})
generator_graph.add_conditional_edges("execution", executionChecker,
                                      {"reportGenerator": "reportGenerator", "executionReview": "executionReview"})
generator_graph.add_conditional_edges("feedbackIteration", feedbackIterationChecker,
                                      {"testMethodGenerator": "testMethodGenerator",
                                       "reportGenerator": "reportGenerator"})
generator_graph.add_conditional_edges("executionReview", reviewChecker,
                                      {"feedbackIteration": "feedbackIteration", "reportGenerator": "reportGenerator"})
generator_graph.add_edge("reportGenerator", "coverageReport")
generator_graph.add_edge("coverageReport", "mutationReport")
generator_graph.add_edge("mutationReport", "addTestCaseToCKG")
generator_graph.add_edge("addTestCaseToCKG", END)

generator_graph = generator_graph.compile()

if __name__ == "__main__":
    try:
        image_data = generator_graph.get_graph().draw_mermaid_png()

        with open("Generator.png", "wb") as f:
            f.write(image_data)
    except Exception as e:
        print(e)
        print("Failed to generate the image.")
    print("Graph compiled successfully.")
