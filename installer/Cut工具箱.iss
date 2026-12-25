; Cut工具箱 安装脚本（Inno Setup 6）
#define MyAppName "Cut工具箱"
#define MyAppVersion "3.0.0"
#define MyAppPublisher "7 Dots"
#define MyAppExeName "Cut工具箱.exe"
#define MyAppId "{{B3F72EA0-3C1D-4A59-9E25-8D74C1F0A517}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppCopyright=7 Dots © 2026
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Cut工具箱 安装程序
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoCopyright=7 Dots © 2026
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Cut工具箱_安装包_v{#MyAppVersion}
SetupIconFile=..\static\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "chinesesimp"; MessagesFile: "ChineseSimplified.isl"

[Messages]
WelcomeLabel1=欢迎安装 [name]
WelcomeLabel2=Cut工具箱是一款剪映辅助效率工具，包含以下功能：%n%n· 字体管理：自动扫描剪映字体，实时预览、导出、安装 / 卸载%n· 美颜预设：读取并同步剪映人物美颜预设，导出 TXT 与 SOP 文档%n· 花字预设：管理账号的字幕 / 花字样式，支持从剪映导入与 JSON 导入导出%n%n即将在您的计算机上安装 [name/ver]。%n建议您在继续安装前关闭其他正在运行的程序。
FinishedHeadingLabel=安装完成 · 版权与开源声明
FinishedLabel=
SelectTasksLabel2=选择您想要安装程序在安装 [name] 时执行的附加任务，然后点击“下一步”。

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "版权与开源声明.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "版权与开源声明.txt"; Flags: dontcopy

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\Cut工具箱.exe"
Type: dirifempty; Name: "{app}"

[Code]
var
  CopyrightLabel: TNewStaticText;
  CopyrightBtn: TNewButton;

procedure OpenCopyrightFile(Sender: TObject);
var
  ErrorCode: Integer;
begin
  ShellExec('open', ExpandConstant('{app}\版权与开源声明.txt'), '', '', SW_SHOWNORMAL, ewNoWait, ErrorCode);
end;

procedure InitializeWizard;
begin
  { 欢迎页：显示软件功能说明 }
  WizardForm.WelcomeLabel2.WordWrap := True;
  WizardForm.WelcomeLabel2.AutoSize := False;
  WizardForm.WelcomeLabel2.Height := ScaleY(118);

  { 完成页版权声明文字（自动换行，宽度随页面宽度） }
  CopyrightLabel := TNewStaticText.Create(WizardForm);
  CopyrightLabel.Parent := WizardForm.FinishedPage;
  CopyrightLabel.AutoSize := False;
  CopyrightLabel.WordWrap := True;
  CopyrightLabel.Visible := False;

  CopyrightBtn := TNewButton.Create(WizardForm);
  CopyrightBtn.Parent := WizardForm.FinishedPage;
  CopyrightBtn.Caption := '查看完整《版权与开源声明》';
  CopyrightBtn.Visible := False;
  CopyrightBtn.OnClick := @OpenCopyrightFile;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
  begin
    { 完成页显示“版权与开源声明” }
    WizardForm.FinishedLabel.Visible := False;

    if WizardForm.Height < ScaleY(600) then
      WizardForm.Height := ScaleY(600);

    CopyrightLabel.Caption :=
      '7 Dots © 2026 · Cut工具箱 v3.0.0' + #13#10 + #13#10 +
      '【开源协议】本软件基于开源组件构建：Python (PSF License)、fontTools (MIT)、' +
      'PyInstaller (GPL v2 附例外条款)、Inno Setup (Inno Setup License)，版权归各自原作者所有。' + #13#10 + #13#10 +
      '【剪映版权提示】本软件为第三方辅助工具，与剪映官方（深圳市脸萌科技有限公司 / 字节跳动）' +
      '无任何关联，亦未获其授权。剪映® 及剪映专业版的商标、界面、素材、字体等版权归其权利人所有。' +
      '本软件仅读取您本机剪映产生的数据文件用于管理本机数据；请勿将导出的素材或字体用于商业传播、' +
      '二次分发或侵权用途，使用请遵守剪映软件许可协议及相关法律法规。';

    CopyrightLabel.Left := WizardForm.FinishedHeadingLabel.Left;
    CopyrightLabel.Top := WizardForm.FinishedHeadingLabel.Top + WizardForm.FinishedHeadingLabel.Height + ScaleY(10);
    CopyrightLabel.Width := WizardForm.FinishedPage.ClientWidth - CopyrightLabel.Left - ScaleX(12);
    CopyrightLabel.Height := ScaleY(270);
    CopyrightLabel.Visible := True;

    CopyrightBtn.Left := CopyrightLabel.Left;
    CopyrightBtn.Top := CopyrightLabel.Top + CopyrightLabel.Height + ScaleY(6);
    CopyrightBtn.Width := ScaleX(210);
    CopyrightBtn.Visible := True;

    if WizardForm.RunList.Visible then
      WizardForm.RunList.Top := CopyrightBtn.Top + CopyrightBtn.Height + ScaleY(8);
  end
  else
  begin
    if Assigned(CopyrightLabel) then CopyrightLabel.Visible := False;
    if Assigned(CopyrightBtn) then CopyrightBtn.Visible := False;
  end;
end;
