using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading.Tasks;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Windowing;
using Windows.ApplicationModel.DataTransfer;
using Windows.Graphics;
using Forms = System.Windows.Forms;

namespace Vibe;

public class Preferences {
    public string Model {get;set;} = "";
    public string Directory {get;set;} = "";
    public int Key {get;set;}
    public int Language {get;set;}
    public int? Mic {get;set;}
    public bool Overlay {get;set;} = true;
    public bool Punctuation {get;set;} = true;
    public bool Remember {get;set;}
    public bool Hidden {get;set;}
    public bool Startup {get;set;}
}

public sealed partial class MainWindow : Window {
    readonly string home = AppContext.BaseDirectory;
    string SettingsPath => Path.Combine(home, "preferences.json");
    string HistoryPath => Path.Combine(home, "history.jsonl");
    readonly Process worker = new();
    readonly Forms.NotifyIcon tray = new();
    readonly List<int?> devices = new(){null};
    readonly string[] shortcuts = {"F9 或右 Ctrl","F9","右 Ctrl","F8","F10","F12"};
    readonly string[] languages = {"zh","en",""};
    Preferences prefs = new();
    string recommended = "", active = "";
    bool quitting, busy = true, paused, initial = true, returnHome;
    Window hud;
    string waveform = "";
    bool recording;
    readonly TextBlock message = new(){FontSize=17,HorizontalAlignment=HorizontalAlignment.Center,VerticalAlignment=VerticalAlignment.Center};
    readonly DispatcherTimer timeout = new(){Interval=TimeSpan.FromSeconds(2)};
    readonly bool check = Environment.GetCommandLineArgs().Contains("--check");

    public MainWindow() {
        InitializeComponent();
        Title = "Vibe Talking";
        ExtendsContentIntoTitleBar = true;
        SetTitleBar(Bar);
        SystemBackdrop = new MicaBackdrop();
        var area = DisplayArea.GetFromWindowId(AppWindow.Id, DisplayAreaFallback.Primary).WorkArea;
        var scale = (double)GetDpiForWindow(WinRT.Interop.WindowNative.GetWindowHandle(this))/96;
        AppWindow.Resize(new SizeInt32(Math.Min(area.Width,(int)(1024*scale)),Math.Min(area.Height,(int)(776*scale))));
        try {
            if(File.Exists(SettingsPath)) prefs = JsonSerializer.Deserialize<Preferences>(File.ReadAllText(SettingsPath)) ?? new();
            if(File.Exists(HistoryPath)) foreach(var item in File.ReadLines(HistoryPath).Reverse())
                History.Items.Add(JsonSerializer.Deserialize<string>(item));
        } catch(Exception e) { Status.Text=e.Message; }
        Keys.ItemsSource=shortcuts;
        Keys.SelectedIndex=Math.Clamp(prefs.Key,0,5);
        Language.ItemsSource=new[]{"普通话","英语","自动检测"};
        Language.SelectedIndex=Math.Clamp(prefs.Language,0,2);
        Overlay.IsChecked=prefs.Overlay;
        Punctuation.IsChecked=prefs.Punctuation;
        Remember.IsChecked=prefs.Remember;
        Hidden.IsChecked=prefs.Hidden;
        Startup.IsChecked=prefs.Startup;
        Nav.SelectedItem=Nav.MenuItems[0];
        AppWindow.Closing+=(_,e)=>{if(!quitting){e.Cancel=true;AppWindow.Hide();}};
        timeout.Tick+=(_,_)=>{timeout.Stop();hud?.AppWindow.Hide();};
        if(!check) {
            tray.Icon=System.Drawing.Icon.ExtractAssociatedIcon(Environment.ProcessPath);
            tray.Text="Vibe Talking";
            tray.MouseClick+=(_,e)=>{if(e.Button==Forms.MouseButtons.Left) ShowMain();};
            var menu=new Forms.ContextMenuStrip();
            menu.Items.Add("打开 Vibe Talking", null, (_,_)=>ShowMain());
            menu.Items.Add("暂停 / 恢复", null, (_,_)=>Request(new{op="pause"}));
            menu.Items.Add("退出", null, (_,_)=>Stop());
            tray.ContextMenuStrip=menu;
            tray.Visible=true;
            if(!prefs.Hidden) Activate();
        }
        if(GpuRuntime.Ready) StartEngine();
        else if(check) PrepareRuntime();
        else {
            Root.Loaded += (_,_)=>PrepareRuntime();
            if(prefs.Hidden) Activate();
        }
    }

    System.Threading.CancellationTokenSource setup;
    async void PrepareRuntime(){
        if(setup!=null)return;
        setup=new();
        Hint.Text="正在检查本机 GPU 组件…";
        Status.Text="正在查找可复用的 NVIDIA 运行库";
        try {
            await Task.Run(()=>GpuRuntime.Reuse());
            if(check && !GpuRuntime.Ready){Fail("未找到匹配的 CUDA 运行库");return;}
            string error="";
            while(!quitting && !GpuRuntime.Ready){
                var prompt=new ContentDialog{
                    XamlRoot=Root.XamlRoot,Title="准备 GPU 语音识别",
                    Content=error+$"需要从 PyPI 下载约 {GpuRuntime.MissingBytes/1e9:0.00} GB 的 NVIDIA 组件。完成后可离线使用。已有完整版可选择其程序目录。",
                    PrimaryButtonText="下载组件",SecondaryButtonText="选择旧版目录",CloseButtonText="退出"
                };
                var choice=await prompt.ShowAsync();
                if(choice==ContentDialogResult.None){Stop();return;}
                if(choice==ContentDialogResult.Secondary){
                    using var dialog=new Forms.FolderBrowserDialog{Description="选择包含旧版 EXE 的文件夹"};
                    if(dialog.ShowDialog()==Forms.DialogResult.OK){
                        string dir=dialog.SelectedPath;
                        await Task.Run(()=>GpuRuntime.Reuse(dir));
                        error="没有找到全部匹配的组件。\n";
                    }
                    continue;
                }
                Progress.Visibility=Cancel.Visibility=Visibility.Visible;
                try{
                    await Task.Run(()=>GpuRuntime.Fetch((name,percent)=>DispatcherQueue.TryEnqueue(()=>{
                        Status.Text=$"下载并校验 {name}  ·  {percent}%";
                        Progress.Value=percent;
                    }),setup.Token));
                }catch(OperationCanceledException){
                    if(quitting)return;
                    setup.Dispose();
                    setup=new();
                    error="下载已暂停，再次下载可续传。\n";
                }catch(Exception ex){error=ex.Message+"\n";}
                Progress.Visibility=Cancel.Visibility=Visibility.Collapsed;
            }
            if(!quitting) StartEngine();
        }catch(Exception ex){Fail(ex.Message);}
    }

    void StartEngine(){
        setup?.Dispose();
        setup=null;
        Hint.Text="正在启动语音引擎…";
        Status.Text="正在连接本地引擎…";
        worker.StartInfo=new(Path.Combine(home,"engine","engine.exe")){
            WorkingDirectory=home, UseShellExecute=false, CreateNoWindow=true,
            RedirectStandardInput=true, RedirectStandardOutput=true, RedirectStandardError=true,
            StandardInputEncoding=new UTF8Encoding(false), StandardOutputEncoding=Encoding.UTF8
        };
        worker.StartInfo.Environment["PYTHONUTF8"]="1";
        worker.OutputDataReceived+=(_,e)=>{
            if(e.Data!=null) DispatcherQueue.TryEnqueue(()=> {
                try { Receive(JsonNode.Parse(e.Data)); }
                catch(Exception ex) { Fail(ex.ToString()); }
            });
        };
        worker.ErrorDataReceived+=(_,e)=>{if(e.Data!=null) Debug.WriteLine(e.Data);};
        worker.EnableRaisingEvents=true;
        worker.Exited+=(_,_)=>DispatcherQueue.TryEnqueue(()=>{if(!quitting)Fail("引擎已退出，请检查 engine 目录和日志。");});
        try { worker.Start();worker.BeginOutputReadLine();worker.BeginErrorReadLine(); }
        catch(Exception e){Fail(e.Message);}
    }

    [System.Runtime.InteropServices.DllImport("user32.dll")]
    static extern uint GetDpiForWindow(IntPtr hwnd);

    void ShowMain(){AppWindow.Show();Activate();}
    void Fail(string error){
        if(check){ConsoleError(error);Environment.Exit(1);}
        ShowMain();Status.Text=error;
    }
    static void ConsoleError(string error)=>File.WriteAllText(Path.Combine(AppContext.BaseDirectory,"startup-error.log"),error);
    void Navigate(NavigationView sender, NavigationViewSelectionChangedEventArgs args){
        if(args.SelectedItem is not NavigationViewItem item || Pages==null)return;
        Heading.Text=item.Content.ToString();
        for(int i=0;i<Pages.Children.Count;i++)
            Pages.Children[i].Visibility=i.ToString()==item.Tag.ToString()?Visibility.Visible:Visibility.Collapsed;
        Scroll.ChangeView(null,0,null,true);
    }
    void ModelsPage(object s,RoutedEventArgs e)=>Nav.SelectedItem=Nav.MenuItems[1];
    void Test(object s,RoutedEventArgs e)=>Request(new{op="test"},"请说话，观察音量条…");
    void Toggle(object s,RoutedEventArgs e)=>Request(new{op="pause"});
    void Quit(object s,RoutedEventArgs e)=>Stop();
    void Stop(){
        if(quitting)return;
        quitting=true;
        setup?.Cancel();
        tray.Dispose();
        timeout.Stop();
        hud?.Close();
        try{worker.StandardInput.Close();}catch(InvalidOperationException){}
        Close();
        Application.Current.Exit();
    }
    void Clear(object s,RoutedEventArgs e)=>Last.Text="";
    void Copy(object s,RoutedEventArgs e)=>Put(Last.Text);
    void CopyHistory(object s,ItemClickEventArgs e)=>Put(e.ClickedItem.ToString());
    void Put(string text){
        if(string.IsNullOrEmpty(text))return;
        var data=new DataPackage();data.SetText(text);Clipboard.SetContent(data);Status.Text="已复制";
    }
    async Task<bool> Confirm(string title,string body){
        var box=new ContentDialog{XamlRoot=Root.XamlRoot,Title=title,Content=body,PrimaryButtonText="删除",CloseButtonText="取消",DefaultButton=ContentDialogButton.Close};
        return await box.ShowAsync()==ContentDialogResult.Primary;
    }
    async void ClearHistory(object s,RoutedEventArgs e){
        if(await Confirm("清空历史记录？","此操作无法撤销。")){
            try{File.Delete(HistoryPath);History.Items.Clear();}catch(Exception ex){Status.Text=ex.Message;}
        }
    }
    void Browse(object s,RoutedEventArgs e){
        if(busy)return;
        using var dialog=new Forms.FolderBrowserDialog{Description="选择模型目录，已有文件不会移动"};
        if(dialog.ShowDialog()!=Forms.DialogResult.OK)return;
        prefs.Directory=dialog.SelectedPath;
        prefs.Model="";
        Apply();
    }
    void Save(object s,RoutedEventArgs e){
        if(busy)return;
        try{
            if(Startup.IsChecked==true!=prefs.Startup){
                using var run=Microsoft.Win32.Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run");
                if(Startup.IsChecked==true)run.SetValue("VibeTalkingWinUI","\""+Environment.ProcessPath+"\"");
                else run.DeleteValue("VibeTalkingWinUI",false);
            }
            prefs.Startup=Startup.IsChecked==true;
            prefs.Hidden=Hidden.IsChecked==true;
            prefs.Key=Keys.SelectedIndex;
            prefs.Language=Language.SelectedIndex;
            prefs.Mic=devices[Mic.SelectedIndex];
            prefs.Overlay=Overlay.IsChecked==true;
            prefs.Punctuation=Punctuation.IsChecked==true;
            prefs.Remember=Remember.IsChecked==true;
            Apply();
        }catch(Exception ex){Status.Text=ex.Message;}
    }
    void Apply(){
        string[] keys=prefs.Key==0?new[]{"f9","right ctrl"}:new[]{prefs.Key==2?"right ctrl":shortcuts[prefs.Key].ToLowerInvariant()};
        Request(new{op="settings",name=prefs.Model,directory=prefs.Directory,hotkeys=keys,language=languages[prefs.Language],mic=prefs.Mic,punctuation=prefs.Punctuation},"正在应用设置…");
    }
    void Write(object command){
        try{worker.StandardInput.WriteLine(JsonSerializer.Serialize(command));worker.StandardInput.Flush();}
        catch(Exception e){Fail(e.Message);}
    }
    void CancelDownload(object s,RoutedEventArgs e){
        if(setup!=null)setup.Cancel();
        else Write(new{op="cancel"});
        Status.Text="正在取消…";
    }
    void Request(object command,string status="请稍候…",bool download=false){
        if(busy)return;
        busy=true;
        Status.Text=status;
        Models.IsHitTestVisible=false;
        Progress.Visibility=Visibility.Visible;
        Progress.IsIndeterminate=true;
        Cancel.Visibility=download?Visibility.Visible:Visibility.Collapsed;
        Write(command);
    }
    void Receive(JsonNode data){
        string kind=(string)data["kind"];
        string status=(string)data["status"]??"";
        switch(kind){
        case "init":
            Gpu.Text=(string)data["gpu"];
            recommended=(string)data["recommended"];
            Mic.Items.Add("系统默认");
            foreach(var entry in data["mics"].AsObject()){
                devices.Add(int.Parse(entry.Key));
                Mic.Items.Add(entry.Key+" · "+(string)entry.Value);
            }
            Mic.SelectedIndex=Math.Max(0,devices.IndexOf(prefs.Mic));
            busy=false;
            Apply();
            break;
        case "state":
            busy=false;
            Progress.Visibility=Cancel.Visibility=Visibility.Collapsed;
            Models.IsHitTestVisible=true;
            Level.Value=0;
            active=(string)data["active"];
            paused=(bool)data["paused"];
            Folder.Text=(string)data["directory"];
            Pause.Content=paused?"恢复输入":"暂停输入";
            ModelState.Text=active==""?"尚未启用模型":"Whisper "+active+"   ·   "+(paused?"已暂停":"就绪");
            Hint.Text=active==""?"选择语音模型":paused?"语音输入已暂停":"按住 "+shortcuts[prefs.Key]+" 说话";
            Status.Text=status;
            Models.Children.Clear();
            foreach(var model in data["models"].AsArray()) AddModel(model);
            if(check){ShowHud("测试",false);Stop();return;}
            if(initial && active==""){Nav.SelectedItem=Nav.MenuItems[1];ShowMain();}
            if(returnHome && active!="")Nav.SelectedItem=Nav.MenuItems[0];
            returnHome=initial=false;
            prefs.Model=active;
            File.WriteAllText(SettingsPath,JsonSerializer.Serialize(prefs));
            break;
        case "progress":
            Progress.IsIndeterminate=false;
            Progress.Value=(int)data["value"];
            if(Progress.Value==100)Cancel.Visibility=Visibility.Collapsed;
            Status.Text=status;
            break;
        case "level":
            Level.Value=(int)data["value"];
            if(recording && prefs.Overlay){
                waveform=waveform[1..]+"▁▂▃▄▅▆▇█"[(int)(Level.Value*7/100)];
                message.Text="录音中    "+waveform;
            }
            break;
        case "speech":
            Status.Text=status;
            recording=status=="录音中";
            waveform="▁▁▁▁▁▁▁▁▁▁▁▁";
            Level.Value=0;
            if(prefs.Overlay)ShowHud(status,true);
            string text=(string)data["text"];
            if(text.Length>0){
                Last.Text=text;
                if(prefs.Remember){
                    File.AppendAllText(HistoryPath,JsonSerializer.Serialize(text)+Environment.NewLine);
                    History.Items.Insert(0,text);
                }
            }
            break;
        case "quit":Stop();break;
        }
    }
    void AddModel(JsonNode model){
        string name=(string)model["name"];
        bool local=(bool)model["installed"];
        var grid=new Grid{ColumnSpacing=8};
        grid.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(1,GridUnitType.Star)});
        grid.ColumnDefinitions.Add(new ColumnDefinition{Width=GridLength.Auto});
        grid.ColumnDefinitions.Add(new ColumnDefinition{Width=GridLength.Auto});
        var info=new StackPanel{Spacing=4};
        info.Children.Add(new TextBlock{Text="Whisper "+name+(name==recommended?"    ·    推荐":""),Style=(Style)Application.Current.Resources["BodyStrongTextBlockStyle"],TextWrapping=TextWrapping.Wrap});
        info.Children.Add(new TextBlock{Text=$"{model["size"]}   ·   建议 {model["gb"]} GB 显存   ·   {model["desc"]}",Opacity=.72,FontSize=12,TextWrapping=TextWrapping.Wrap});
        grid.Children.Add(info);
        if(local){
            var remove=new Button{Content="删除"};
            remove.Click+=async (_,_)=>{
                if(!busy && await Confirm("删除 "+name+"？","此操作会删除本地文件，使用中的模型将停止输入。"))
                    Request(new{op="remove",name});
            };
            Grid.SetColumn(remove,1);grid.Children.Add(remove);
        }
        var use=new Button{Content=name==active?"使用中":local?"启用":"下载并启用",IsEnabled=name!=active,MinWidth=104};
        if(name==recommended)use.Style=(Style)Application.Current.Resources["AccentButtonStyle"];
        use.Click+=(_,_)=>{returnHome=true;Request(new{op="use",name},local?"正在加载模型…":"正在下载并校验…",!local);};
        Grid.SetColumn(use,2);grid.Children.Add(use);
        Models.Children.Add(new Border{Child=grid,Padding=new Thickness(16,10,16,10),CornerRadius=new CornerRadius(8),Background=(Brush)Application.Current.Resources["CardBackgroundFillColorDefaultBrush"]});
    }
    void ShowHud(string text,bool show){
        if(hud==null){
            hud=new Window{Content=message,SystemBackdrop=new DesktopAcrylicBackdrop()};
            var presenter=OverlappedPresenter.Create();
            presenter.SetBorderAndTitleBar(false,false);
            presenter.IsAlwaysOnTop=true;
            presenter.IsResizable=false;
            hud.AppWindow.SetPresenter(presenter);
            hud.AppWindow.IsShownInSwitchers=false;
        }
        timeout.Stop();
        message.Text=text;
        var bounds=Forms.Screen.FromPoint(Forms.Cursor.Position).WorkingArea;
        double scale=GetDpiForWindow(WinRT.Interop.WindowNative.GetWindowHandle(this))/96.0;
        int w=(int)(340*scale),h=(int)(64*scale);
        hud.AppWindow.MoveAndResize(new RectInt32(bounds.Left+(bounds.Width-w)/2,bounds.Bottom-2*h,w,h));
        if(show)hud.AppWindow.Show(false);
        if(text!="录音中" && text!="正在识别")timeout.Start();
    }
}
