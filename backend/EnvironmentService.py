import os
import subprocess
import javalang
import threading
import xml.etree.ElementTree as ET
from LoggerManager import LoggerManager


# Warning: this is not a stable dependency, it may be removed in the future
from Config import CKGConstruction_Jar_Path


def singleton(cls):
    instances = {}

    def get_instance(*args, **kwargs):
        if cls not in instances:
            instances[cls] = cls(*args, **kwargs)
        return instances[cls]

    return get_instance


def check_infor(func):
    def wrapper(self, *args, **kwargs):
        missing = []
        if self.inject_dir is None:
            missing.append("inject_dir")
        if self.test_file_name is None:
            missing.append("test_file_name")
        if self.test_code is None:
            missing.append("test_code")
        if self.base_path is None:
            missing.append("base_path")
        if missing:
            pass # evosuite special
            # raise Exception(f"The following variables must be set before running test: {', '.join(missing)}.")
        return func(self, *args, **kwargs)

    return wrapper


# @singleton
class EnvironmentService:
    def __init__(self):
        self._current_path = os.getcwd()
        self.base_path = None
        self.inject_dir = None
        self.test_file_name = None
        self.test_code = None
        self.ready_to_test = False
        self.lock = threading.Lock()
        self.number = 1
        self.env = os.environ.copy()
        self.env["JAVA_HOME"] = "/Users/mac/Desktop/env/jdk-11.0.21.jdk/Contents/Home"
        self.env["PATH"] = self.env["JAVA_HOME"] + "/bin:" + self.env["PATH"]

    @property
    def current_path(self):
        return self._current_path

    def set_base_path(self, base_path):
        self.base_path = base_path

    def set_inject_dir(self, inject_dir):
        self.inject_dir = inject_dir

    def get_inject_dir(self):
        return self.inject_dir

    def set_test_infor(self, test_file_name, test_code):
        self.test_file_name = test_file_name
        self.test_code = test_code
        if self.test_file_name.endswith(".java"):
            self.test_file_name = self.test_file_name[:-5]

    def set_test_file_name(self, test_file_name):
        self.test_file_name = test_file_name
        self.ready_to_test = True

    @check_infor
    def syntax_check(self):
        try:
            javalang.parse.parse(self.test_code)
            return True, "Syntax check passed."
        except javalang.parser.JavaSyntaxError as e:
            return False, e

    @check_infor
    def test_code_inject(self):
        inject_path = os.path.join(self.inject_dir, self.test_file_name + ".java")
        if not os.path.exists(self.inject_dir):
            os.makedirs(self.inject_dir)
        try:
            with open(inject_path, "w") as f:
                f.write(self.test_code)
                self.ready_to_test = True
        except Exception:
            raise Exception(f"Failed to inject test code to file: {inject_path}.")

    def total_test_remove(self):
        if not self.base_path:
            raise Exception("base_path is not set. Please set it before removing tests.")

        target_dir = os.path.join(self.base_path, "src", "test")
        if os.path.exists(target_dir):
            try:
                subprocess.run("rm -rf src/test/*", shell=True, check=True, cwd=self.base_path)
                print("[✓] All test cases removed from src/test")
            except subprocess.CalledProcessError as e:
                raise RuntimeError(f"Failed to remove test cases: {e}")
        else:
            print("[!] src/test directory does not exist")


    @check_infor
    def test_code_remove(self):
        inject_path = os.path.join(self.inject_dir, self.test_file_name + ".java")
        self.ready_to_test = False
        if os.path.exists(inject_path):
            os.remove(inject_path)
            return True
        return False

    @check_infor
    def compile_test(self):
        if not self.ready_to_test:
            raise Exception("Environment is not ready to run test.")

        LoggerManager().logger.info(f"=============== START COMPILE TEST ===============")
        # print("=============== START COMPILE TEST ===============")
        compile_command = ["mvn", "clean", "test-compile", f"-Dtest={self.test_file_name}"]
        LoggerManager().logger.info(f"execute command: {' '.join(compile_command)}")
        # print(f"execute command: {' '.join(compile_command)}")

        result = subprocess.run(compile_command, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, cwd=self.base_path)

        compile_output = result.stdout
        if "BUILD SUCCESS" in compile_output:
            return True, compile_output
        elif "BUILD FAILURE" in compile_output:
            return False, compile_output
        else:
            raise Exception("can not find result in compile output.")

    @check_infor
    def execute_test(self):
        if not self.ready_to_test:
            raise Exception("Environment is not ready to run test.")

        LoggerManager().logger.info(f"=============== START EXECUTE TEST ===============")
        # print("=============== START EXECUTE TEST ===============")
        test_command = ["mvn", "clean", "test", f"-Dtest={self.test_file_name}"]
        LoggerManager().logger.info(f"execute command: {' '.join(test_command)}")
        # print(f"execute command: {' '.join(test_command)}")

        try:
            result = subprocess.run(test_command, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, cwd=self.base_path, timeout=30, env=self.env)

            test_output = result.stdout
            if "BUILD SUCCESS" in test_output:
                return True, test_output
            elif "BUILD FAILURE" in test_output:
                return False, test_output
            else:
                raise Exception("can not find result in execute output.")

        except subprocess.TimeoutExpired as e:
            return False, f"Time out: The process exceeded the 20-second limit. Command: {' '.join(test_command)}"

        except Exception as e:
            return False, f"Error: {str(e)}"

    @check_infor
    def total_execute_test(self):
        if not self.ready_to_test:
            raise Exception("Environment is not ready to run test.")

        LoggerManager().logger.info(f"=============== START EXECUTE TEST ===============")
        # print("=============== START EXECUTE TEST ===============")
        test_command = ["mvn", "clean", "test"]
        LoggerManager().logger.info(f"execute command: {' '.join(test_command)}")
        # print(f"execute command: {' '.join(test_command)}")

        try:
            result = subprocess.run(test_command, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, cwd=self.base_path, timeout=20)

            test_output = result.stdout
            if "BUILD SUCCESS" in test_output:
                return True, test_output
            elif "BUILD FAILURE" in test_output:
                return False, test_output
            else:
                raise Exception("can not find result in execute output.")

        except subprocess.TimeoutExpired as e:
            return False, f"Time out: The process exceeded the 20-second limit. Command: {' '.join(test_command)}"

        except Exception as e:
            return False, f"Error: {str(e)}"

    @check_infor
    def dependency_generate(self):
        LoggerManager().logger.info(f"=============== START DEPENDENCY GENERATE ===============")
        # print("=============== START DEPENDENCY GENERATE ===============")
        dependency_command = ["mvn", "dependency:copy-dependencies"]
        LoggerManager().logger.info(f"execute command: {' '.join(dependency_command)}")
        # print(f"execute command: {' '.join(dependency_command)}")

        result = subprocess.run(dependency_command, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, cwd=self.base_path)
        test_output = result.stdout
        if "BUILD SUCCESS" in test_output:
            return True, test_output
        elif "BUILD FAILURE" in test_output:
            return False, test_output
        else:
            raise Exception("can not find result in execute output.")

    def run_compile_test(self, test_code: str, test_file_name: str):
        with self.lock:
            self.set_test_infor(test_file_name, test_code)
            syntax_result, syntax_output = self.syntax_check()
            if not syntax_result:
                return {"result": "Syntax Error", "output": syntax_output}

            self.test_code_inject()
            compile_result, compile_output = self.compile_test()
            if not compile_result:
                self.test_code_remove()
                return {"result": "Compile Error", "output": compile_output}
            self.test_code_remove()
            return {"result": "Success", "output": compile_output}

    def run_execute_test(self, test_code: str, test_file_name: str):
        with self.lock:
            self.set_test_infor(test_file_name, test_code)
            self.test_code_inject()
            execute_result, execute_output = self.execute_test()
            if not execute_result:
                self.test_code_remove()
                return {"result": "Execute Error", "output": execute_output}
            self.test_code_remove()
            return {"result": "Success", "output": execute_output}

    def run_compile_and_execute_test(self, test_code: str, test_file_name: str):
        with self.lock:
            self.set_test_infor(test_file_name, test_code)
            syntax_result, syntax_output = self.syntax_check()
            if not syntax_result:
                return {"result": "Syntax Error", "output": syntax_output}

            self.test_code_inject()
            compile_result, compile_output = self.compile_test()
            if not compile_result:
                self.test_code_remove()
                return {"result": "Compile Error", "output": compile_output}
            execute_result, execute_output = self.execute_test()
            if not execute_result:
                self.test_code_remove()
                return {"result": "Execute Error", "output": execute_output}
            self.test_code_remove()
            return {"result": "Success", "output": execute_output}

    def simple_run_coverage_test(self, package_name, class_name, focal_method_signature: str, start_line: int, end_line: int):
        with self.lock:
            self.total_execute_test()
            exec_file = os.path.join(self.base_path, "target", "jacoco.exec")
            if not os.path.exists(exec_file):
                self.test_code_remove()
                return {"result": "Error", "output": "Jacoco exec file not found."}

            LoggerManager().logger.info(f"=============== START COVERAGE CALCULATE ===============")
            # print("=============== START COVERAGE CALCULATE ===============")
            coverage_command = ["mvn", "jacoco:report"]
            LoggerManager().logger.info(f"execute command: {' '.join(coverage_command)}")
            # print(f"execute command: {' '.join(coverage_command)}")

            result = subprocess.run(coverage_command, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, cwd=self.base_path)

            coverage_output = result.stdout
            self.test_code_remove()
            if "BUILD SUCCESS" in coverage_output:
                return self.parse_jacoco_report(package_name, class_name, focal_method_signature, start_line, end_line)
            elif "BUILD FAILURE" in coverage_output:
                return {"result": "Error", "output": coverage_output}
            else:
                raise Exception("can not find result in compile output.")

    def direct_run_coverage_test(self, test_file_name: str, package_name, class_name,
                          focal_method_signature: str, boundary_list: list):
        with self.lock:
            self.set_test_file_name(test_file_name)
            self.execute_test()
            exec_file = os.path.join(self.base_path, "target", "jacoco.exec")
            if not os.path.exists(exec_file):
                # self.test_code_remove()
                return [{"result": "Error", "output": "Jacoco exec file not found."}]

            LoggerManager().logger.info(f"=============== START COVERAGE CALCULATE ===============")
            # print("=============== START COVERAGE CALCULATE ===============")
            coverage_command = ["mvn", "jacoco:report"]
            LoggerManager().logger.info(f"execute command: {' '.join(coverage_command)}")
            # print(f"execute command: {' '.join(coverage_command)}")

            result = subprocess.run(coverage_command, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, cwd=self.base_path, env=self.env)

            coverage_output = result.stdout
            # self.test_code_remove()
            if "BUILD SUCCESS" in coverage_output:
                return [self.parse_jacoco_report(package_name, class_name, "", start_line, end_line) for start_line, end_line in boundary_list]
            elif "BUILD FAILURE" in coverage_output:
                return [{"result": "Error", "output": coverage_output}]
            else:
                raise Exception("can not find result in compile output.")

    def run_coverage_test(self, test_code: str, test_file_name: str, package_name, class_name,
                          focal_method_signature: str, start_line: int, end_line: int):
        with self.lock:
            self.set_test_infor(test_file_name, test_code)
            self.test_code_inject()
            self.execute_test()
            exec_file = os.path.join(self.base_path, "target", "jacoco.exec")
            if not os.path.exists(exec_file):
                self.test_code_remove()
                return {"result": "Error", "output": "Jacoco exec file not found."}

            LoggerManager().logger.info(f"=============== START COVERAGE CALCULATE ===============")
            # print("=============== START COVERAGE CALCULATE ===============")
            coverage_command = ["mvn", "jacoco:report"]
            LoggerManager().logger.info(f"execute command: {' '.join(coverage_command)}")
            # print(f"execute command: {' '.join(coverage_command)}")

            result = subprocess.run(coverage_command, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, cwd=self.base_path, env=self.env)

            coverage_output = result.stdout
            self.test_code_remove()
            if "BUILD SUCCESS" in coverage_output:
                return self.parse_jacoco_report(package_name, class_name, focal_method_signature, start_line, end_line)
            elif "BUILD FAILURE" in coverage_output:
                return {"result": "Error", "output": coverage_output}
            else:
                raise Exception("can not find result in compile output.")

    def parse_jacoco_report(self, package_name, class_name, focal_method_signature: str, start_line: int,
                            end_line: int):
        xml_path = os.path.join(self.base_path, "target", "site", "jacoco", "jacoco.xml")
        if not os.path.exists(xml_path):
            return {"result": "Error", "output": "Jacoco XML report not found."}
        tree = ET.parse(xml_path)
        root = tree.getroot()
        package_name = package_name.replace(".", "/")
        class_name = class_name.replace(".", "/")
        source_file_name = None

        covered_lines = set()
        missed_lines = set()
        total_lines, covered_lines_count = 0, 0
        total_branches, covered_branches_count = 0, 0

        for package in root.findall("package"):
            if package.get("name") != package_name:
                continue

            for class_element in package.findall("class"):
                if class_element.get("name") == class_name or class_element.get("name").endswith("/" + class_name):
                    source_file_name = class_element.get("sourcefilename")
                    break

            if not source_file_name:
                return {"result": "Error", "output": "Source file not found."}

            for source_file in package.findall("sourcefile"):
                if source_file.get("name") != source_file_name:
                    continue

                for line in source_file.findall("line"):
                    line_number = int(line.get("nr"))
                    if not (start_line <= line_number <= end_line):
                        continue

                    missed_instr = int(line.get("mi", "0"))  # missed instructions
                    covered_instr = int(line.get("ci", "0"))  # covered instructions
                    missed_branches = int(line.get("mb", "0"))  # missed branches
                    covered_branches = int(line.get("cb", "0"))  # covered branches

                    if missed_instr == 0 and covered_instr > 0:
                        covered_lines.add(line_number)
                    else:
                        missed_lines.add(line_number)

                    covered_lines_count += covered_instr > 0
                    total_lines += 1

                    covered_branches_count += covered_branches
                    total_branches += missed_branches + covered_branches

        line_coverage = (covered_lines_count / total_lines) * 100 if total_lines > 0 else 0
        branch_coverage = (covered_branches_count / total_branches) * 100 if total_branches > 0 else line_coverage

        return {
            "result": "Success",
            "output": {
                "function_name": focal_method_signature,
                "line_coverage": line_coverage,
                "branch_coverage": branch_coverage,
                "covered_lines": sorted(list(covered_lines)),
                "missed_lines": sorted(list(missed_lines))
            }
        }

    def simple_run_mutation_test(self, package_name, class_name, start_line, end_line):
        with self.lock:
            self.total_execute_test()
            LoggerManager().logger.info(f"=============== START MUTATION CALCULATE ===============")
            mutation_command = ["mvn", "org.pitest:pitest-maven:mutationCoverage",
                                f"-DtargetClasses={class_name}"]
            LoggerManager().logger.info(f"execute command: {' '.join(mutation_command)}")

            result = subprocess.run(mutation_command, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, cwd=self.base_path)

            mutation_output = result.stdout
            # self.test_code_remove()
            if "BUILD SUCCESS" in mutation_output:
                return self.parse_pitest_report(start_line, end_line)
            elif "BUILD FAILURE" in mutation_output:
                return {"result": "Error", "output": mutation_output}
            else:
                raise Exception("can not find result in mutation output.")

    def direct_run_mutation_test(self, package_name: str, focal_class_name: str, test_file_name: str, boundary_list: list):
        # "mvn org.pitest:pitest-maven:mutationCoverage -DtargetClasses=org.apache.commons.cli.Option -DtargetTests=org.apache.commons.cli.OptionTest"
        with self.lock:
            self.set_test_file_name(test_file_name)
            execute_result, execute_output = self.execute_test()
            if not execute_result:
                # self.test_code_remove()
                return [{"result": "Error", "output": "Compilation or execution error. Environment is not ready to run mutation test."}]
            class_name = package_name + "." + focal_class_name
            test_name = package_name + "." + self.test_file_name
            LoggerManager().logger.info(f"=============== START MUTATION TEST ===============")
            # print("=============== START MUTATION TEST ===============")
            mutation_command = ["mvn", "org.pitest:pitest-maven:mutationCoverage",
                                f"-DtargetClasses={class_name}",
                                f"-DtargetTests={test_name}"]
            LoggerManager().logger.info(f"execute command: {' '.join(mutation_command)}")
            # print(f"execute command: {' '.join(mutation_command)}")

            result = subprocess.run(mutation_command, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, cwd=self.base_path, env=self.env)

            mutation_output = result.stdout
            # self.test_code_remove()
            if "BUILD SUCCESS" in mutation_output:
                return [self.parse_pitest_report(start_line, end_line) for start_line, end_line in boundary_list]
            elif "BUILD FAILURE" in mutation_output:
                return [{"result": "Error", "output": mutation_output}]
            else:
                raise Exception("can not find result in mutation output.")

    def run_mutation_test(self, package_name: str, focal_class_name: str, test_code: str, test_file_name: str, start_line: int, end_line: int):
        # "mvn org.pitest:pitest-maven:mutationCoverage -DtargetClasses=org.apache.commons.cli.Option -DtargetTests=org.apache.commons.cli.OptionTest"
        with self.lock:
            self.set_test_infor(test_file_name, test_code)
            self.test_code_inject()
            execute_result, execute_output = self.execute_test()
            if not execute_result:
                self.test_code_remove()
                return {"result": "Error", "output": "Compilation or execution error. Environment is not ready to run mutation test."}
            class_name = package_name + "." + focal_class_name
            test_name = package_name + "." + self.test_file_name
            LoggerManager().logger.info(f"=============== START MUTATION TEST ===============")
            # print("=============== START MUTATION TEST ===============")
            mutation_command = ["mvn", "org.pitest:pitest-maven:mutationCoverage",
                                f"-DtargetClasses={class_name}",
                                f"-DtargetTests={test_name}"]
            LoggerManager().logger.info(f"execute command: {' '.join(mutation_command)}")
            # print(f"execute command: {' '.join(mutation_command)}")

            result = subprocess.run(mutation_command, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, cwd=self.base_path, env=self.env)

            mutation_output = result.stdout
            self.test_code_remove()
            if "BUILD SUCCESS" in mutation_output:
                return self.parse_pitest_report(start_line, end_line)
            elif "BUILD FAILURE" in mutation_output:
                return {"result": "Error", "output": mutation_output}
            else:
                raise Exception("can not find result in mutation output.")

    def parse_pitest_report(self, start_line: int, end_line: int):
        xml_path = os.path.join(self.base_path, "target", "pit-reports", "mutations.xml")
        if not os.path.exists(xml_path):
            return {"result": "Error", "output": "Jacoco XML report not found."}
        tree = ET.parse(xml_path)
        root = tree.getroot()

        total_mutations = 0
        survived_mutants = 0
        filtered_mutations = []

        for mutation in root.findall(".//mutation"):
            line_number = int(mutation.find("lineNumber").text)
            if not (start_line <= line_number <= end_line):
                continue

            total_mutations += 1
            status = mutation.get("status")
            class_name = mutation.find("mutatedClass").text
            method_name = mutation.find("mutatedMethod").text
            description = mutation.find("description").text
            mutator = mutation.find("mutator").text
            num_tests = mutation.get("numberOfTestsRun")
            killing_test = mutation.find("killingTest").text if mutation.find("killingTest") is not None else "None"

            if status != "KILLED":
                survived_mutants += 1

            filtered_mutations.append({
                "Class": class_name,
                "Method": method_name,
                "Line": line_number,
                "Mutator": mutator,
                "Description": description,
                "Status": status,
                "Tests Run": num_tests,
                "Killing Test": killing_test
            })

        killed_mutants = total_mutations - survived_mutants
        mutation_score = (killed_mutants / total_mutations) * 100 if total_mutations > 0 else 0

        return {
            "result": "Success",
            "output": {
                "mutation_score": mutation_score,
                "filtered_mutations": filtered_mutations
            }
        }

    def simple_fix(self, test_code):
        if "package" in test_code:
            test_code = test_code.replace("package", "// package")
        marker = "src/test/java" if self.inject_dir.find("src/test/java") != -1 else "src/test"
        package_name = self.inject_dir.split(marker, 1)[-1].strip(os.sep).replace(os.sep, ".")
        test_code = "package " + package_name + ";\n\n" + test_code
        return test_code

    def add_test_to_CKG(self, test_code: str, test_file_name: str):
        with self.lock:
            self.set_test_infor(test_file_name, test_code)
            self.test_code_inject()
            self.compile_test()
            self.dependency_generate()
            jar_path = CKGConstruction_Jar_Path
            cmd = ["java", "-jar", jar_path,
                   "-p", self.inject_dir,
                   "-u", "bolt://localhost:7687",
                   "-n", "neo4j",
                   "-w", "123456",
                   "-t",
                   "-c"]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.test_code_remove()
            if result.returncode == 0:
                return {"result": "Success", "output": result.stdout}
            else:
                return {"result": "Error", "output": result.stderr}

####################### EVOSUITE #######################
    def generate_by_evosuite(self, focal_clazz_fq_name):

        evosuite_jar = "/Users/mac/Desktop/TestAgents/evosuite-1.2.0.jar"
        project_cp = "target/classes"
        search_budget = 60

        print(f"[*] Generating tests for class: {focal_clazz_fq_name}")

        cmd = [
            "java", "-jar", evosuite_jar,
            "-class", focal_clazz_fq_name,
            "-projectCP", project_cp
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.base_path)
            print(result.stdout)
            if result.returncode != 0:
                print(f"[!] EvoSuite exited with errors:\n{result.stderr}")
            else:
                print("[+] Test generation finished.")
        except Exception as e:
            print(f"[!] Failed to run EvoSuite: {e}")

    def clear_test_files(self):
        try:
            subprocess.run("rm -rf src/test/java/*", shell=True, check=True, cwd=self.base_path)
            print("[✓] Cleared src/test/java")

            print("[*] Running mvn clean compile")
            subprocess.run("mvn clean compile", shell=True, check=True, cwd=self.base_path)
            print("[✓] Maven compile succeeded")

        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"[✗] Maven compile failed\nCommand: {e.cmd}\nExit code: {e.returncode}")

    def move_test_file(self):
        cmd = "cp -r evosuite-tests/* src/test/java/"
        try:
            subprocess.run(cmd, shell=True, check=True, cwd=self.base_path)
            print("[✓] Test files moved to src/test/java/")
        except subprocess.CalledProcessError as e:
            print(f"[!] Failed to move test files: {e}")

    def run_evosuite_test_case(self):
        pass
