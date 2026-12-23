using Microsoft.UI.Xaml;
using System;
using System.IO;
using System.Threading;
namespace Vibe;
public partial class App : Application {
    Window main;
    Mutex instance;
    public App() {
        InitializeComponent();
        UnhandledException += (_,e)=>File.WriteAllText(Path.Combine(AppContext.BaseDirectory,"startup-error.log"),e.Exception.ToString());
    }
    protected override void OnLaunched(LaunchActivatedEventArgs args) {
        instance=new Mutex(true,"VibeTalking04",out var first);
        if(!first){System.Windows.Forms.MessageBox.Show("程序已在运行，请从托盘打开。");Exit();return;}
        main=new MainWindow();
    }
}
