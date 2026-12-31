// Cursor de Lumbre. Solo dibuja eventos que recibe por la tubería del dueño.
using System;
using System.Diagnostics;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Markup;
using System.Windows.Threading;

static class Puntero {
    [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr h,int i);
    [DllImport("user32.dll")] static extern int SetWindowLong(IntPtr h,int i,int style);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h,IntPtr z,int x,int y,int w,int height,uint flags);
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] static extern bool SetWindowDisplayAffinity(IntPtr h,uint affinity);
    static string last;
    static volatile bool eof;
    static void Read(){
        try{
            string line;
            while((line=Console.ReadLine())!=null)Interlocked.Exchange(ref last,line);
        }catch(System.IO.IOException){}finally{eof=true;}
    }
    [STAThread] static int Main(string[] args){
        SetProcessDPIAware();
        int pid;
        if(args.Length!=1||!Int32.TryParse(args[0],out pid))return 2;
        using(var owner=Process.GetProcessById(pid))
        using(var xml=Assembly.GetExecutingAssembly().GetManifestResourceStream("Puntero.xaml")){
            var w=(Window)XamlReader.Load(xml);
            var pulse=(UIElement)w.FindName("Pulse");
            if(w.ShowActivated||w.Focusable||pulse==null)return 3;
            var h=new WindowInteropHelper(w).EnsureHandle();
            const int flags=0x080000A0;
            SetWindowLong(h,-20,GetWindowLong(h,-20)|flags);
            if((GetWindowLong(h,-20)&flags)!=flags)return 4;
            SetWindowDisplayAffinity(h,0x11);
            var clock=Stopwatch.StartNew();
            long sent=-2000;
            var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(22)};
            var app=new Application{ShutdownMode=ShutdownMode.OnExplicitShutdown};
            timer.Tick+=delegate{
                if(eof||owner.HasExited){app.Shutdown();return;}
                var line=Interlocked.Exchange(ref last,null);
                if(line!=null){
                    string[] parts=line.Split(' ');
                    int x,y;
                    if(parts.Length!=3||!Int32.TryParse(parts[0],out x)||!Int32.TryParse(parts[1],out y))return;
                    pulse.Visibility=parts[2]=="1"?Visibility.Visible:Visibility.Hidden;
                    if(!w.IsVisible){w.Opacity=0;w.Show();}
                    var dpi=System.Windows.Media.VisualTreeHelper.GetDpi(w);
                    SetWindowPos(h,new IntPtr(-1),x-(int)Math.Round(59*dpi.DpiScaleX),y-(int)Math.Round(59*dpi.DpiScaleY),0,0,0x11);
                    sent=clock.ElapsedMilliseconds;
                }
                long age=clock.ElapsedMilliseconds-sent;
                if(age>=900){if(w.IsVisible)w.Hide();}
                else{
                    w.Opacity=Math.Min(1,(900-age)/360.0);
                    pulse.Opacity=Math.Max(0,1-age/340.0);
                }
            };
            new Thread(Read){IsBackground=true}.Start();
            timer.Start();
            Console.WriteLine("OK");
            Console.Out.Flush();
            return app.Run();
        }
    }
}
