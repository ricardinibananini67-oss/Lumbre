using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Media;

partial class Lumbre {
    Button floatingPause;
    bool pausedTask;
    string lastCheck="";
    [DllImport("user32.dll", EntryPoint="GetWindowLongW")] static extern int ActivityStyle(IntPtr h,int n);
    [DllImport("user32.dll", EntryPoint="SetWindowLongW")] static extern int SetActivityStyle(IntPtr h,int n,int v);
    void NoActivate(Window win){
        var handle=new WindowInteropHelper(win).Handle;
        SetActivityStyle(handle,-20,ActivityStyle(handle,-20)|0x08000000);
    }
    void SetupActivity(){
        On("PauseTask",delegate{SwitchPause();});
        On("CancelTask",delegate{Cancel();});
        On("Game",delegate{Panel("Modo de juego");});
        On("Memory",delegate{Panel("Memoria local");});
        var clear=new MenuItem{Header="Borrar memoria y estilo…"};
        clear.Click+=delegate{
            if(work==null && !inCall && MessageBox.Show(w,"¿Borrar el índice de proyectos, los contadores y el estilo compartido? Se conservarán los archivos y los perfiles por modelo.",
              "Lumbre · Memoria",MessageBoxButton.YesNo,MessageBoxImage.Question,MessageBoxResult.No)==MessageBoxResult.Yes)
                Panel("Vaciar memoria");
        };
        var menu=new ContextMenu();
        menu.Items.Add(clear);
        Btn("Memory").ContextMenu=menu;
    }
    void Panel(string request){
        if(work!=null || inCall)return;
        Mute();
        Start("panel",request);
    }
    void ResourceEvent(Dictionary<string,object> d){
        if(!d.ContainsKey("light"))return;
        bool lite=d["light"] is bool && (bool)d["light"];
        var b=Btn("Game");
        b.Content=lite?"Juego ✓":"Juego";
        b.Foreground=Color(lite?"#FFAC72":"#CCD0DA");
        b.Background=Color(lite?"#432B1E":"#26272D");
    }
    void ClearActivity(){
        pausedTask=false;
        lastCheck="";
        El<Border>("LiveTask").Visibility=Visibility.Collapsed;
        Btn("PauseTask").Content="Pausar";
    }
    void SwitchPause(){
        if(work==null || stopped || job=="listen" || job=="voice")return;
        try{
            work.StandardInput.WriteLine(pausedTask?"resume":"pause");
            work.StandardInput.Flush();
        }catch{Status("La tarea ya terminó.");}
    }
    bool ActivityEvent(string kind,string text,Dictionary<string,object> d){
        if(kind=="resources"){ResourceEvent(d);return true;}
        if(kind=="result" && job=="panel"){
            terminal=true;
            if(requestText=="Memoria local")Line("assistant",text);
            else Line("plan",text);
            return true;
        }
        if(kind=="paused"){
            pausedTask=d.ContainsKey("paused") && (bool)d["paused"];
            var toggle=pausedTask?"Reanudar":"Pausar";
            Btn("PauseTask").Content=toggle;
            if(floatingPause!=null)floatingPause.Content=toggle;
            Txt("StepCheck").Text=pausedTask?"Pausa en el próximo punto seguro":lastCheck;
            if(activityLabel!=null)activityLabel.Text=pausedTask?"Pausa al terminar el paso":"Reanudando…";
            return true;
        }
        if(kind!="activity" && kind!="progress")return false;
        if(kind=="progress" && job!="files" && El<Border>("LiveTask").Visibility==Visibility.Visible && text.StartsWith("Preparando "))return false;
        int done=Convert.ToInt32(d["value"]),total=Math.Max(1,Convert.ToInt32(d["total"]));
        var panel=El<Border>("LiveTask");
        string label=Math.Min(total,done+1)+" de "+total+"  ·  "+text;
        if(kind=="progress")label=text;
        lastCheck=kind=="progress"?"Comprobar el archivo en disco":Get(d,"check");
        if(done>=total)lastCheck="Comprobando el resultado final…";
        Txt("StepTitle").Text=label;
        Txt("StepCheck").Text=pausedTask?"Pausa en el próximo punto seguro":lastCheck;
        var bar=El<ProgressBar>("StepBar");
        bar.Maximum=total;bar.Value=done;
        panel.Visibility=Visibility.Visible;
        if(d.ContainsKey("steps")){
            var steps=json.ConvertToType<string[]>(d["steps"]);
            var lines=new List<string>();
            for(int i=0;i<steps.Length;i++)lines.Add((i<done?"✓  ":i==done?"›  ":"○  ")+steps[i]);
            panel.ToolTip=String.Join("\n",lines);
        }else panel.ToolTip=label;
        if(minimized){
            ShowActivity();
            if(activityLabel!=null){
                activityLabel.Text=label;activityLabel.ToolTip=panel.ToolTip;
                activityProgress.Maximum=total;activityProgress.Value=done;
            }
        }
        return kind=="activity";
    }
}
