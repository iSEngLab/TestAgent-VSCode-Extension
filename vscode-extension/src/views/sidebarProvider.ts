import * as vscode from 'vscode';
import * as path from 'path';
import { getTestableMethods, hasDirectTestClazz } from '../utils/cypherQuery';

export class SidebarProvider implements vscode.TreeDataProvider<SidebarItem> {
  private _onDidChangeTreeData: vscode.EventEmitter<SidebarItem | undefined | void> =
    new vscode.EventEmitter<SidebarItem | undefined | void>();
  readonly onDidChangeTreeData: vscode.Event<SidebarItem | undefined | void> =
    this._onDidChangeTreeData.event;

  private testableMethods: SidebarItem[] = [];

  constructor(private readonly extensionUri: vscode.Uri) {}

  getTreeItem(element: SidebarItem): vscode.TreeItem {
    return element;
  }

  async getChildren(element?: SidebarItem): Promise<SidebarItem[]> {
    if (!element) {
      return [
        new SidebarItem(
          'Configure Settings',
          vscode.TreeItemCollapsibleState.None,
          {
            command: 'testagent.configure',
            title: 'Configure Settings',
          },
          this.getIconPath('settings')
        ),
        new SidebarItem(
          'Show Knowledge Graph',
          vscode.TreeItemCollapsibleState.None,
          {
            command: 'testagent.showGraph',
            title: 'Show Knowledge Graph',
          },
          this.getIconPath('graph')
        ),
        new SidebarItem(
          'Generate Knowledge Graph',
          vscode.TreeItemCollapsibleState.None,
          {
            command: 'testagent.generateGraph',
            title: 'Generate Knowledge Graph',
          },
          this.getIconPath('generate')
        ),
        new SidebarItem(
          'Testable Methods',
          vscode.TreeItemCollapsibleState.Collapsed,
          undefined,
          this.getIconPath('testableMethods'),
          'testableMethodsRoot'
        ),
      ];
    }

    if (element.label === 'Testable Methods') {
      if (this.testableMethods.length === 0) {
        vscode.window.showInformationMessage('Fetching testable methods...');
        const methods = await getTestableMethods();
        console.log('Fetched testable methods:', methods);

        const testFlags = await Promise.all(
          methods.map(m => hasDirectTestClazz(m.nodeId))
        );

        this.testableMethods = methods.map(
          (method, idx) =>
            new SidebarItem(
              method.signature,
              vscode.TreeItemCollapsibleState.None,
              undefined,
              testFlags[idx]
                ? this.getIconPath('method-tested')
                : this.getIconPath('method'),
              'methodNode',
              method.nodeId,
              method.absolutePath,
              method.startLine
            )
        );
      }
      return this.testableMethods;
    }

    return [];
  }

  getParent(element: SidebarItem): SidebarItem | null {
    if (element.contextValue === 'methodNode') {
      return new SidebarItem(
        'Testable Methods',
        vscode.TreeItemCollapsibleState.Collapsed,
        undefined,
        this.getIconPath('testableMethods')
      );
    }
    return null;
  }

  refresh(): void {
    this.testableMethods = [];
    this._onDidChangeTreeData.fire();
  }

  private getIconPath(iconName: string): { light: vscode.Uri; dark: vscode.Uri } {
    return {
      light: vscode.Uri.joinPath(this.extensionUri, 'resources', 'light', `${iconName}.svg`),
      dark: vscode.Uri.joinPath(this.extensionUri, 'resources', 'dark', `${iconName}.svg`),
    };
  }
}

export class SidebarItem extends vscode.TreeItem {
  constructor(
    public readonly label: string,
    public readonly collapsibleState: vscode.TreeItemCollapsibleState,
    public readonly command?: vscode.Command,
    public readonly iconPath?: { light: vscode.Uri; dark: vscode.Uri },
    public readonly contextValue?: string,
    public readonly nodeId?: number,
    public readonly absolutePath?: string,
    public readonly startLine?: number
  ) {
    super(label, collapsibleState);
    this.command = command;
    this.iconPath = iconPath;
    this.contextValue = contextValue;
    this.nodeId = nodeId;
    this.absolutePath = absolutePath;
    this.startLine = startLine;
  }
}