using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Media;
using System.Windows.Threading;

partial class Lumbre {
    static readonly string[] Levels={"ask","auto","full"};
    static readonly string[] LevelLabels={"Solicitar aprobación","Aprobar por mí","Acceso completo"};
    static readonly string[] Explanations={
        "Pregunta antes de controlar la pantalla, abrir sitios o realizar tareas.",
        "Permite las acciones habituales. Consulta antes de descargar, editar archivos o realizar acciones de riesgo.",
        "Permite usar el ratón, el teclado, archivos e internet con los permisos de tu cuenta de Windows. Conserva las protecciones sensibles."
    };
    int permissionIndex=0;
    string requestText="",requestLevel="ask";
    bool actionGranted,actionSeen,testingPermissions;
    WindowState beforeTask;
    Popup choices;
    Border menu;
    TextBlock[] marks=new TextBlock[3], captions=new TextBlock[3];
    void Permissions(){
        menu=new Border{Width=492,Background=Color("#28292E"),BorderBrush=Color("#49494E"),
            BorderThickness=new Thickness(1),CornerRadius=new CornerRadius(14),Padding=new Thickness(7),UseLayoutRounding=true};
        var rows=new StackPanel();
        var top=new DockPanel{Margin=new Thickness(12,8,10,8)};
        var help=new Button{Content="Más información",Padding=new Thickness(5,3,5,3),FontSize=12,Foreground=Color("#CFD2DD"),Style=(Style)w.FindResource(typeof(Button))};
        help.Click+=delegate{
            choices.IsOpen=false;
            MessageBox.Show(w,"La elección se aplica a las órdenes del chat, la llamada, Pantalla y Descargas durante esta sesión.\n\n"+
                "Al reiniciar se vuelve a solicitar aprobación. Simular nunca envía entradas. Las decisiones del sistema y del motor de seguridad se mantienen, incluso con acceso completo.\n\n"+
                "Deja la ventana de destino detrás de Lumbre. Para detener una tarea en pantalla, pulsa Esc dos veces.",
                "Permisos de Lumbre",MessageBoxButton.OK,MessageBoxImage.Information);
        };
        DockPanel.SetDock(help,Dock.Right);top.Children.Add(help);
        top.Children.Add(new TextBlock{Text="¿Cómo se aprueban las acciones de Lumbre?",VerticalAlignment=VerticalAlignment.Center,FontSize=13,Foreground=Color("#BDC0CC")});
        rows.Children.Add(top);
        for(int j=0;j<3;j++){
            int idx=j;
            var row=new DockPanel();
            marks[j]=new TextBlock{Text="✓",Width=22,VerticalAlignment=VerticalAlignment.Center,FontSize=17,Foreground=Color("#FF995A")};
            DockPanel.SetDock(marks[j],Dock.Right);row.Children.Add(marks[j]);
            var col=new StackPanel();
            captions[j]=new TextBlock{Text=LevelLabels[j],FontSize=15,FontWeight=FontWeights.SemiBold};
            col.Children.Add(captions[j]);
            col.Children.Add(new TextBlock{Text=Explanations[j],TextWrapping=TextWrapping.Wrap,LineHeight=19,
                Margin=new Thickness(0,3,10,0),FontSize=13,Foreground=Color("#BEC0C9")});
            row.Children.Add(col);
            var opt=new Button{Style=(Style)w.FindResource(typeof(Button)),Padding=new Thickness(12,8,8,8),
                Content=row,HorizontalContentAlignment=HorizontalAlignment.Stretch};
            opt.Click+=delegate{SetPermission(idx);choices.IsOpen=false;};
            rows.Children.Add(opt);
        }
        menu.Child=rows;TextOptions.SetTextFormattingMode(menu,TextFormattingMode.Display);
        choices=new Popup{Child=menu,PlacementTarget=Btn("Access"),Placement=PlacementMode.Top,VerticalOffset=-5,
                          StaysOpen=false,AllowsTransparency=true,PopupAnimation=PopupAnimation.Fade};
        On("Access",delegate{choices.IsOpen=!choices.IsOpen;});
        SetPermission(0);
        w.Deactivated+=delegate{choices.IsOpen=false;};
    }
    void SetPermission(int idx){
        if(idx<0 || idx>=Levels.Length)return;
        if(current!=null && permissionIndex!=idx){current.Pending="";ClearProject();}
        permissionIndex=idx;
        Txt("AccessLabel").Text=LevelLabels[idx];
        Btn("Access").ToolTip=Explanations[idx];
        Btn("Access").Background=Color(idx==2?"#482C1B":"#282528");
        for(int i=0;i<3;i++){
            marks[i].Opacity=i==idx?1:0;
            captions[i].Foreground=Color(i==idx?"#FFA05C":"#FAFAFC");
        }
    }
    void HideForTask(){
        if(minimized)return;
        beforeTask=w.WindowState;
        choices.IsOpen=false;
        minimized=true;w.WindowState=WindowState.Minimized;
        w.TaskbarItemInfo.ProgressState=System.Windows.Shell.TaskbarItemProgressState.Indeterminate;
        WatchStop();
    }
    void PrepareAction(Dictionary<string,object> d){
        if(work==null || stopped || actionSeen)return;
        actionSeen=true;
        string route=Get(d,"route");
        bool screen=route=="screen" || route=="lectura" || route=="files";
        bool project=route=="project";
        bool valid=Get(d,"text")==requestText && Get(d,"permission")==requestLevel &&
            (job=="chat" || job=="reply" || (job=="projects" && project) || ((job=="screen" || job=="files") && live && route==job)) &&
            (project || screen || route=="app" || route=="sitio") && d.ContainsKey("confirm") && d["confirm"] is bool;
        bool ask=project || requestLevel=="ask" || !valid || (bool)d["confirm"];
        var source=work;
        if(inCall)State("Petición de escritorio","Micrófono en pausa mientras se revisa la tarea.");
        if(valid && ask){
            string context=project?"Se guardarán archivos únicamente en .lumbre\\proyectos. Sin ejecutar ni compilar.":screen?"Se usará la pantalla principal. Deja el destino detrás de Lumbre.":route=="sitio"?
                "Se abrirá el navegador y se usará internet.":"Se abrirá una aplicación de Windows.";
            var detail=Get(d,"detalle");
            if(project && requestText.TrimStart().StartsWith("Probar ",StringComparison.OrdinalIgnoreCase) && detail.Contains("WebAssembly"))context="Laboratorio local · Acceso de solo lectura a la biblioteca de Python, sin montar tus carpetas. Límite de 14 segundos por ejecución.";
            if(testingPermissions && testCall)testDetail=detail;
            if(!String.IsNullOrEmpty(detail))context+="\n\n"+detail;
            if(project && context.Length>1250)context=context.Substring(0,1250)+"…";
            valid=!testingPermissions && MessageBox.Show(w,context+"\n\n"+requestText+"\n\n¿Permites esta tarea?",
                "Lumbre · "+LevelLabels[permissionIndex],MessageBoxButton.YesNo,MessageBoxImage.Question,
                MessageBoxResult.No)==MessageBoxResult.Yes;
        }
        if(source!=work || stopped || closing)return;
        if(testingPermissions)valid=false;
        actionGranted=valid;
        if(testingPermissions && testCall){
            testRequests++;
            testGranted|=valid;
        }
        if(valid){
            if(inCall)State("Realizando la tarea","Micrófono en pausa. Esc dos veces para detener.");
            if(screen)HideForTask();
            else Status("Abriendo el destino solicitado…");
        }
        try{
            source.StandardInput.WriteLine(json.Serialize(new {token=Get(d,"token"),ok=valid}));
            source.StandardInput.Flush();
        }catch{Cancel();}
    }
    int CheckPermissions(string path){
        testingPermissions=true;
        if(permissionIndex!=0)return 6;
        for(int i=0;i<3;i++){
            SetPermission(i);
            if(Txt("AccessLabel").Text!=LevelLabels[i] || marks[i].Opacity!=1)return 7;
        }
        if(path!=null){
            // Previsualización sin abrir ventanas ni utilizar el dispositivo de entrada.
            var parent=(Grid)w.Content;
            choices.Child=null;Grid.SetColumnSpan(menu,2);menu.Margin=new Thickness(19,0,0,179);
            menu.VerticalAlignment=VerticalAlignment.Bottom;menu.HorizontalAlignment=HorizontalAlignment.Left;
            parent.Children.Add(menu);Snapshot(path);parent.Children.Remove(menu);choices.Child=menu;
        }
        SetPermission(0);
        var frame=new DispatcherFrame();
        var watch=Stopwatch.StartNew();
        var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(80)};
        input.Text="Abre YouTube";Submit();
        timer.Tick+=delegate{if(work==null || watch.Elapsed.TotalSeconds>15)frame.Continue=false;};
        timer.Start();Dispatcher.PushFrame(frame);timer.Stop();
        bool pass=actionSeen && !actionGranted && terminal && current.Context.Count==2 &&
            current.Context[1]["content"].Contains("cancelada");
        CloseJob(work);CloseJob(health);
        return pass?0:8;
    }
}
