using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Speech.Synthesis;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shell;
using System.Windows.Threading;
using System.Runtime.InteropServices;

partial class Lumbre {
    static readonly string root = AppDomain.CurrentDomain.BaseDirectory;
    static readonly string home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
    static readonly string python = Path.Combine(root,@"motor-local\python.exe");
    readonly JavaScriptSerializer json = new JavaScriptSerializer {MaxJsonLength=4194304};
    Window w, activity;
    TextBlock activityLabel;
    ProgressBar activityProgress;
    DispatcherTimer escTimer;
    TextBox input;
    StackPanel thread;
    Process work, voice, health;
    SpeechSynthesizer audio;
    bool live, closing, talking, stopped, terminal, minimized, fromMic, sendSpoken;
    string job, mode="chat";
    readonly string[] names={"chat","screen","files","projects"};
    readonly string[] titles={"Chat","Screen","Files","Projects"};
    class Session {
        internal string Mode, Name, Draft="", Pending="";
        internal string Project="", ProjectStage="", ProjectFolder="";
        internal bool Testable;
        internal List<Tuple<string,string>> Lines = new List<Tuple<string,string>>();
        internal List<Dictionary<string,string>> Context = new List<Dictionary<string,string>>();
    }
    readonly List<Session> sessions=new List<Session>();
    Session current;
    static Brush Color(string value) {return (Brush)new BrushConverter().ConvertFromString(value);}
    T El<T>(string key) where T:FrameworkElement {return (T)w.FindName(key);}
    TextBlock Txt(string name){return El<TextBlock>(name);}
    Button Btn(string name){return El<Button>(name);}
    void On(string key,Action f){Btn(key).Click+=delegate{f();};}
    void Later(Action f){if(!closing) w.Dispatcher.BeginInvoke(f);}
    static Visibility Vis(bool show){return show?Visibility.Visible:Visibility.Collapsed;}
    static string Get(Dictionary<string,object> d,string key){return d.ContainsKey(key)?Convert.ToString(d[key]):"";}
    static string[] fields(string value){return value.Split('|');}
    readonly string[][] cards={
        new []{
            "E8EF|Hacer una cuenta|Calcula el costo de una tanda de ventanas.|Si cinco perfiles de 6 metros cuestan juntos $950.00, ¿cuánto cuesta un metro en promedio?",
            "E8A5|Entender un texto|Resume las ideas clave en pocas palabras.|Resume este texto en tres ideas principales y una conclusión breve.\n",
            "E943|Escribir código|Prepara un ejemplo en Python paso a paso.|Escribe una función de Python para calcular los sobrantes de un perfil considerando la pérdida de cada corte."
        },new []{
            "E7B3|Leer la pantalla|Identifica el contenido de la ventana visible.|Describe la ventana que tienes delante en dos frases, sin realizar cambios.",
            "E8D2|Revisar un aviso|Entiende un mensaje de error y sus opciones.|Lee el aviso visible y explica qué significa y cuáles son mis opciones. Solo observa.",
            "E70F|Escribir una nota|Añade una línea al editor que tengas abierto.|En el documento vacío del Bloc de notas visible, escribe una sola vez «Prueba de Lumbre». No guardes ni cierres."
        },new []{
            "E9F9|Hojas de cálculo|Localiza los Excel que se ven en la página.|Descarga todas las hojas de Excel visibles.",
            "EA90|Archivos por partes|Comprueba la numeración antes de empezar.|Descarga todas las partes visibles del archivo comprimido.",
            "E8A5|Documentos PDF|Revisa la lista y elige qué archivos guardar.|Descarga los PDF visibles."
        },new []{
            "E8EF|Cotizar ventanas|Calcula el perfil, el IVA y el importe final.|Crea un proyecto en Python para cotizar marcos de ventanas por metro, con cantidad e IVA.",
            "E9F9|Control de gastos|Registra gastos en CSV y agrupa por mes.|Haz un proyecto en Python para registrar gastos por categoría en CSV con resumen mensual.",
            "E943|Inventario|Controla entradas, salidas y existencias.|Crea un proyecto de inventario en Python con entradas y salidas, historial en JSON y exportación de existencias en CSV."
        }};
    void Init(){
        w=(Window)XamlReader.Parse(File.ReadAllText(Path.Combine(root,"Lumbre.xaml"),Encoding.UTF8));
        w.TaskbarItemInfo=new TaskbarItemInfo();
        input=El<TextBox>("Input"); thread=El<StackPanel>("Thread");
        Permissions();InitCall();SetupPreferences();
        var icon=new DrawingVisual();
        using(var d=icon.RenderOpen()){
            d.DrawRoundedRectangle(Color("#191A1F"),null,new Rect(0,0,64,64),14,14);
            d.PushTransform(new TranslateTransform(7,1));
            d.DrawGeometry((Brush)w.Resources["Ember"],null,(Geometry)w.Resources["Fire"]);
        }
        var image=new RenderTargetBitmap(64,64,96,96,PixelFormats.Pbgra32); image.Render(icon); w.Icon=image;
        SetupProjects();
        SetupActivity();
        for(int i=0;i<names.Length;i++){
            int j=i;
            On(titles[i],delegate{if(work==null && mode!=names[j]) Select(sessions.FirstOrDefault(x=>x.Mode==names[j]),names[j]);});
            if(i<3)On("Card"+i,delegate{if(work==null){input.Text=fields(cards[Array.IndexOf(names,mode)][j])[3];input.CaretIndex=input.Text.Length; input.Focus();}});
        }
        On("New",delegate{if(work==null) Select(null,mode);});
        On("Refresh",delegate{ReadCatalog();Health();});
        On("Go",delegate{if(work==null) Submit();else Cancel();});
        On("Mic",Dictate);
        On("Sim",delegate{SetMode(false);});
        On("Live",delegate{SetMode(true);});
        On("Speak",delegate{ToggleVoice(!talking);});
        input.TextChanged+=delegate{Txt("Placeholder").Visibility=Vis(input.Text.Length==0);};
        input.GotKeyboardFocus+=delegate{El<Border>("Composer").BorderBrush=Color("#8D644B");};
        input.LostKeyboardFocus+=delegate{El<Border>("Composer").BorderBrush=Color("#42454F");};
        input.PreviewKeyDown+=delegate(object sender,KeyEventArgs e){
            if(e.Key==Key.Enter && Keyboard.Modifiers==ModifierKeys.None){e.Handled=true;if(work==null)Submit();}
        };
        w.PreviewKeyDown+=delegate(object sender,KeyEventArgs e){
            if(editingNow){
                if(e.Key==Key.Escape){e.Handled=true;if(modelMenu.IsOpen)modelMenu.IsOpen=false;else DismissPreferences();}
                if(e.Key==Key.S && Keyboard.Modifiers==ModifierKeys.Control){e.Handled=true;SavePreferences();}
                return;
            }
            if(inCall){
                if(e.Key==Key.Escape){e.Handled=true;EndCall("Llamada terminada.");}
                else if(e.Key==Key.F8 && !e.IsRepeat){e.Handled=true;PauseCall();}
                return;
            }
            if(e.Key==Key.Escape){Mute();Cancel();}
            if(e.Key==Key.F8 && !e.IsRepeat){e.Handled=true;Dictate();}
            if(e.Key==Key.N && Keyboard.Modifiers==ModifierKeys.Control && work==null) Select(null,mode);
        };
        w.Closing+=delegate{closing=true;if(inCall)EndCall("");Cancel();HideActivity();CloseJob(work);CloseJob(health);CloseJob(voice);Mute();if(audio!=null)audio.Dispose();};
        w.Loaded+=delegate{input.Focus();Health();};
        Select(null,"chat");
    }
    void Select(Session session,string next){
        if(work!=null || inCall)return;
        Mute();
        if(current!=null){current.Draft=input.Text;current.Pending="";if(current.ProjectStage=="clarify")ClearProject();}
        if(session==null){
            session=new Session{Mode=next,Name="Sin título"};
            sessions.Insert(0,session);
            sessions.RemoveAll(s=>s!=session && s.Lines.Count==0 && s.Draft=="");
        }
        current=session; mode=session.Mode; int index=Array.IndexOf(names,mode);
        input.Text=session.Draft;input.CaretIndex=input.Text.Length;
        for(int i=0;i<names.Length;i++){
            Btn(titles[i]).Background=Color(i==index?"#303137":"Transparent");
            Btn(titles[i]).Foreground=Color(i==index?"#FFF5EE":"#B9BBC6");
            if(i==3)continue;
            string[] parts=fields(cards[index][i]);
            Txt("I"+i).Text=char.ConvertFromUtf32(Convert.ToInt32(parts[0],16));
            Txt("T"+i).Text=parts[1];Txt("D"+i).Text=parts[2];
        }
        Txt("Heading").Text=new[]{"¿Qué hacemos hoy?","¿Qué ves en pantalla?","¿Qué archivos necesitas?","¿Qué quieres construir?"}[index];
        Txt("Subtitle").Text=new[]{"Haz una pregunta o pide una tarea. Por ejemplo, «Abre la Calculadora».",
            "Deja la ventana de destino detrás de Lumbre. Al enviar, Lumbre se minimizará.",
            "Deja el navegador detrás de Lumbre con los enlaces directos a la vista.",
            "Revisa el plan y los archivos antes de crearlos. También puedes retomar un proyecto guardado."}[index];
        Txt("Placeholder").Text=new[]{"Escríbele a "+displayName+"…","Describe el objetivo y la ventana de destino…","Por ejemplo, descarga los 8 archivos .xlsx visibles…","Describe tu idea, el lenguaje y cómo comprobar el resultado…"}[index];
        El<Border>("Switch").Visibility=Vis(index==1 || index==2);
        ProjectButtons();
        Btn("Call").Visibility=Vis(index==0);
        SetMode(false); History();thread.Children.Clear();
        foreach(var pair in session.Lines) RenderLine(pair.Item1,pair.Item2);
        Content();input.Focus();
    }
    void SetMode(bool enabled){
        live=enabled && (mode=="screen" || mode=="files");
        Btn("Live").Background=Color(live?"#81401C":"Transparent");
        Btn("Sim").Background=Color(live?"Transparent":"#303238");
        Txt("Footer").Text=mode=="chat"?(talking?"F8 para hablar y enviar    ·    Esc para detener la voz":"Enter para enviar    ·    Mayús + Enter para otra línea    ·    F8 para dictar"):
            (mode=="screen"?"Se analiza la pantalla principal en tu equipo. ":"Se necesitan enlaces directos visibles. ")+
            (live?"Pulsa Esc dos veces para detener.":"La simulación no realiza cambios.");
        Status(mode=="chat"?"":live?(mode=="files"?"Elige los archivos antes del primer clic.":"Acciones reales con protección activa."):"Vista previa sin cambios.");
        if(mode=="projects"){
            Txt("Footer").Text="Enter para planear    ·    F8 para dictar    ·    Pruebas aisladas con autorización";
            Status("");
        }
        Btn("Go").ToolTip=live?"Ejecutar en la ventana visible":"Enviar · Enter";
        Btn("Go").Background=Color(live?"#FF7754":"#FF9049");
    }
    void History(){
        var list=El<StackPanel>("History"); list.Children.Clear();
        foreach(var s in sessions){
            var copy=s;
            var b=new Button{HorizontalContentAlignment=HorizontalAlignment.Stretch,Padding=new Thickness(11,9,9,9),
                Background=Color(s==current?"#28262A":"Transparent"),Margin=new Thickness(0,0,0,3),ToolTip=s.Name};
            var row=new DockPanel();
            var glyph=new TextBlock{Text=new[]{"\uE8BD","\uE7F4","\uE896","\uE8B7"}[Array.IndexOf(names,s.Mode)],
                Style=(Style)w.Resources["Symbol"],FontSize=14,Foreground=Color(s==current?"#FF9A60":"#A3A6B1"),Margin=new Thickness(0,0,9,0)};
            row.Children.Add(glyph);
            row.Children.Add(new TextBlock{Text=s.Name,TextTrimming=TextTrimming.CharacterEllipsis,FontSize=13,Foreground=Color(s==current?"#F4F4F6":"#B5B6C2")});
            b.Content=row;b.Click+=delegate{Select(copy,copy.Mode);}; list.Children.Add(b);
        }
    }
    void Content(){
        bool any=thread.Children.Count>0;
        El<StackPanel>("Welcome").Visibility=Vis(!any && !inCall);
        El<StackPanel>("CallWelcome").Visibility=Vis(!any && inCall);
        El<ScrollViewer>("Scroll").Visibility=Vis(any);
        El<ScrollViewer>("Scroll").ScrollToEnd();
    }
    void RenderLine(string role,string value){
        if(role=="project"){RenderProject(value);return;}
        int sep=role.IndexOf('|');
        string source=sep<0?"":role.Substring(sep+1);
        if(sep>=0)role=role.Substring(0,sep);
        var box=new Border{Margin=new Thickness(0,3,0,12),CornerRadius=new CornerRadius(12),Padding=new Thickness(16,12,16,14),
            Background=Color(role=="user"?"#26282E":role=="error"?"#302422":role=="plan"?"#1D2025":"Transparent")};
        var panel=new StackPanel();
        string caption=role=="user"?"Tú":role=="error"?"Revisión necesaria":role=="plan"?(source.StartsWith("Control")?(mode=="files"?"Archivos visibles":"Plan de trabajo"):"Modelo local"):displayName;
        panel.Children.Add(new TextBlock{Text=caption+(source.Length>0?"   ·   "+source:""),TextWrapping=TextWrapping.Wrap,
            Foreground=Color(role=="user"?"#B8BFCE":role=="plan"?"#9FC4DD":"#FFA36A"),FontWeight=FontWeights.SemiBold,FontSize=13,Margin=new Thickness(0,0,0,6)});
        var msg=new TextBox{Text=value,TextWrapping=TextWrapping.Wrap,IsReadOnly=true,BorderThickness=new Thickness(0),
            Background=Brushes.Transparent,Foreground=Color("#E4E5EB"),FontSize=role=="plan"?14:16,Padding=new Thickness(0),IsReadOnlyCaretVisible=false};
        if(role=="plan"){msg.MaxHeight=180;msg.VerticalScrollBarVisibility=ScrollBarVisibility.Auto;}
        panel.Children.Add(msg);box.Child=panel;thread.Children.Add(box);
    }
    void Line(string role,string value){
        if((role=="assistant" || role=="plan") && lastOrigin!="")role+="|"+lastOrigin;
        if(role=="user" && current.Lines.Count==0){current.Name=value.Replace("\r"," ").Replace("\n"," ");History();}
        current.Lines.Add(Tuple.Create(role,value));RenderLine(role,value);Content();
    }
    void Status(string value){
        Txt("Status").Text=value;Txt("Status").ToolTip=value;
        if(activityLabel!=null)activityLabel.Text=value;
    }
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
    [DllImport("user32.dll")] static extern bool SetWindowDisplayAffinity(IntPtr handle,uint affinity);
    void WatchStop(){
        bool down=false;
        var clock=Stopwatch.StartNew();
        long prev=-2000;
        escTimer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(32)};
        escTimer.Tick+=delegate{
            bool key=GetAsyncKeyState(27)<0;
            if(key && !down){
                if(clock.ElapsedMilliseconds-prev<1000)Cancel();
                prev=clock.ElapsedMilliseconds;
            }
            down=key;
        };
        escTimer.Start();
    }
    void ShowActivity(){
        if(activity!=null || closing || stopped)return;
        var area=SystemParameters.WorkArea;
        activity=new Window{WindowStyle=WindowStyle.None,ResizeMode=ResizeMode.NoResize,ShowActivated=false,
            ShowInTaskbar=false,Topmost=true,Width=425,Height=38,Top=area.Top,Left=area.Left+(area.Width-425)/2,
            Background=Color("#1D1E22"),Title="Lumbre · Actividad",FontFamily=w.FontFamily};
        activity.Resources=w.Resources;
        var dock=new DockPanel{Margin=new Thickness(12,3,6,3)};
        var stop=new Button{Content="Detener",Foreground=Color("#FFAB75"),FontSize=12,Padding=new Thickness(7,2,7,3)};
        stop.Click+=delegate{Cancel();};
        DockPanel.SetDock(stop,Dock.Right);dock.Children.Add(stop);
        floatingPause=new Button{Content="Pausar",FontSize=12,Padding=new Thickness(7,2,7,3),
            ToolTip="En control de pantalla usa la tecla Pausa. Mover el ratón puede detener la tarea."};
        floatingPause.Click+=delegate{SwitchPause();};
        DockPanel.SetDock(floatingPause,Dock.Right);dock.Children.Add(floatingPause);
        activityProgress=new ProgressBar{Height=3,Background=Color("#3A3735"),Foreground=Color("#FF9141"),BorderThickness=new Thickness(0)};
        DockPanel.SetDock(activityProgress,Dock.Bottom);dock.Children.Add(activityProgress);
        activityLabel=new TextBlock{Foreground=Brushes.White,VerticalAlignment=VerticalAlignment.Center,TextTrimming=TextTrimming.CharacterEllipsis,FontSize=13};
        dock.Children.Add(activityLabel);activity.Content=dock;
        activity.Closing+=delegate{if(activity!=null && !closing)Cancel();};
        activity.Show();
        NoActivate(activity);
        SetWindowDisplayAffinity(new System.Windows.Interop.WindowInteropHelper(activity).Handle,0x11);
    }
    void HideActivity(){
        floatingPause=null;
        if(escTimer!=null){escTimer.Stop();escTimer=null;}
        if(activity!=null){var old=activity;activity=null;activityLabel=null;activityProgress=null;old.Close();}
    }
    void Busy(bool value){
        Btn("Memory").IsEnabled=Btn("Game").IsEnabled=!value && !inCall;
        ClearActivity();
        El<WrapPanel>("ProjectTools").IsEnabled=!value && !inCall;
        Btn("PreferencesButton").IsEnabled=!value && !inCall;
        Btn("Access").IsEnabled=!value || (inCall && job=="listen");
        if(value)choices.IsOpen=false;
        value=value || inCall;
        foreach(var name in fields("Modes|History|New|Mic|Switch|Refresh|Welcome|Call"))El<FrameworkElement>(name).IsEnabled=!value;
        input.IsReadOnly=value;
        Txt("GoIcon").Text=value?"\uE71A":"\uE74A";
        Btn("Go").ToolTip=value?"Detener":"Enviar · Enter";
        if(!value){El<ProgressBar>("Meter").Visibility=Visibility.Collapsed; w.TaskbarItemInfo.ProgressState=TaskbarItemProgressState.None;}
    }
    void Mute(){if(audio!=null)audio.SpeakAsyncCancelAll();}
    void Dictate(){
        if(work!=null || inCall)return;
        Mute();
        sendSpoken=mode=="chat" && talking && String.IsNullOrWhiteSpace(input.Text);
        Start("voice","");
    }
    void ToggleVoice(bool enabled){
        Mute();
        if(enabled && audio==null){
            try{
                audio=new SpeechSynthesizer();
                var spanish=audio.GetInstalledVoices().First(v=>v.Enabled && v.VoiceInfo.Culture.TwoLetterISOLanguageName=="es");
                audio.SelectVoice(spanish.VoiceInfo.Name);
                audio.SpeakCompleted+=Spoken;
                if(testCall)audio.SetOutputToNull();
            }catch{if(audio!=null)audio.Dispose();audio=null;Status("Windows no tiene una voz en español disponible.");return;}
        }
        talking=enabled;
        Txt("SpeakLabel").Text=enabled?"Voz activada":"Leer en voz alta";
        Txt("SpeakerIcon").Foreground=Color(enabled?"#FF985E":"#BFC1CB");
        if(mode=="chat" && work==null)SetMode(false);
    }
    ProcessStartInfo Info(string args){
        return new ProcessStartInfo(python,"-B -u lumbre.py "+args){WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true,
            RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8};
    }
    static void CloseJob(Process proc){
        try{if(proc!=null && !proc.HasExited){if(proc.StartInfo.RedirectStandardInput)proc.StandardInput.Close();if(!proc.WaitForExit(650))proc.Kill();}}catch{}
    }
    void Health(){
        if(health!=null || closing)return;
        try{
            var p=new Process{StartInfo=Info("--check")};
            p.OutputDataReceived+=delegate(object o,DataReceivedEventArgs e){if(e.Data!=null)Later(delegate{
                try{var d=json.Deserialize<Dictionary<string,object>>(e.Data);
                    if(Get(d,"kind")=="health"){
                        ResourceEvent(d);
                        Light("Dot",(bool)d["model"]);Light("VoiceDot",(bool)d["voice"]);
                    }
                }catch{}
            });};
            p.EnableRaisingEvents=true;
            p.Exited+=delegate{Later(delegate{p.WaitForExit();health=null;p.Dispose();});};
            health=p;p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();
        }catch{health=null;Status("No pude comprobar el motor local.");}
    }
    void Light(string name,bool ready){
        var d=El<System.Windows.Shapes.Ellipse>(name);
        d.Fill=Color(ready?"#64D5A2":"#F1AB64");d.ToolTip=name=="VoiceDot"?(ready?"Whisper Small · integrado en Lumbre · español":"Para activar el micrófono ejecuta Preparar voz.bat"):(ready?"Servicio local disponible":"Se iniciará al usarlo");
    }
    void Submit(){
        if(inCall)return;
        string t=input.Text.Trim();
        if(t.Length==0){input.Focus();return;}
        Mute(); Line("user",t); input.Clear();Start(mode,t);
    }
    void Start(string next,string text){
        stopped=false; terminal=false;job=next;fromMic=next=="voice";lastOrigin="";
        requestLevel=Levels[permissionIndex];requestText=text;actionGranted=false;actionSeen=false;
        Busy(true);Status(fromMic?"Preparando el micrófono…":"Preparando la tarea…");
        minimized=false;
        try{
            if(!live && (next=="screen" || next=="files"))HideForTask();
            if(next=="voice" || next=="listen"){StartRecognition(next);return;}
            var p=new Process{StartInfo=Info("")};
            p.OutputDataReceived+=delegate(object sender,DataReceivedEventArgs e){
                if(e.Data==null)Later(delegate{if(work==p)Finish(p);});
                else Later(delegate{if(work==p && !stopped)Event(e.Data);});
            };
            work=p;
            var req=json.Serialize(new {mode=next,text=text,live=live,permission=requestLevel,pending=current.Pending,project=current.Project,history=current.Context.Skip(Math.Max(0,current.Context.Count-100)).ToArray()});
            if(next!="panel")current.Pending="";
            p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();
            p.StandardInput.WriteLine(Convert.ToBase64String(Encoding.UTF8.GetBytes(req)));p.StandardInput.Flush();
        }catch{CloseJob(work);work=null;Busy(false);Restore();if(inCall)EndCall("No pude iniciar la voz local.");else Status("No pude iniciar el controlador local.");}
    }
    void Restore(){HideActivity();if(minimized && !closing){w.WindowState=beforeTask==WindowState.Maximized?WindowState.Maximized:WindowState.Normal;w.Activate();minimized=false;w.TaskbarItemInfo.ProgressState=TaskbarItemProgressState.None;}}
    void Cancel(){
        if(work==null || stopped)return;
        stopped=true;Status("Deteniendo la tarea…");
        var p=work;
        try{p.StandardInput.WriteLine("stop");p.StandardInput.Flush();}catch{}
        if(!closing){
            var timer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(2)};
            timer.Tick+=delegate{timer.Stop();if(work==p)CloseJob(p);};timer.Start();
        }
    }
    void Finish(Process p){
        if(inCall){FinishCallJob(p);return;}
        work=null;Restore();Busy(false);
        if(!terminal && !stopped)Line("error","No recibí un resultado del motor. La tarea no está confirmada.");
        Status(stopped?"Tarea detenida.":fromMic && terminal && input.Text.Length>0?"Revisa el dictado y pulsa Enter.":"");
        if(job=="screen" || job=="files")SetMode(false);
        try{p.StandardInput.Close();}catch{}
        p.Dispose();input.Focus();input.CaretIndex=input.Text.Length;
        if(fromMic && sendSpoken && terminal && talking && !stopped && !closing && !String.IsNullOrWhiteSpace(input.Text)){
            sendSpoken=false;Submit();return;
        }
        if((job=="voice" || job=="chat") && !stopped) Health();
    }
    void Event(string line){
        Dictionary<string,object> d;
        try{d=json.Deserialize<Dictionary<string,object>>(line);}catch{return;}
        if(d==null)return;
        string kind=Get(d,"kind"),text=Get(d,"text");
        if(ActivityEvent(kind,text,d))return;
        if(kind=="project"){ProjectEvent(d);return;}
        if(kind=="result"||kind=="plan")lastOrigin=Source(d);
        if(kind=="result" && !stopped && Get(d,"origin")=="control" && (job=="chat" || job=="reply"))
            current.Pending=Get(d,"pending");
        if(kind=="action"){PrepareAction(d);return;}
        if(inCall && CallEvent(kind,text,d))return;
        switch(kind){
            case "status": Status(text);break;
            case "plan": Line("plan",text);break;
            case "level":case "progress":
                if(kind=="progress" && minimized)ShowActivity();
                var bar=El<ProgressBar>("Meter");bar.Visibility=Visibility.Visible;
                bar.Maximum=kind=="level"?100:Convert.ToDouble(d["total"]);bar.Value=Convert.ToDouble(d["value"]);
                Status(text);
                if(kind=="progress"){w.TaskbarItemInfo.ProgressState=TaskbarItemProgressState.Normal;
                    if(activityProgress!=null){activityProgress.Maximum=bar.Maximum;activityProgress.Value=bar.Value;}
                    w.TaskbarItemInfo.ProgressValue=bar.Value/bar.Maximum;w.TaskbarItemInfo.Description=text;}
                break;
            case "dictation":
                terminal=true; input.Text=(input.Text.TrimEnd()+" "+text).Trim();break;
            case "result":
                terminal=true;Line("assistant",text);
                if(job=="chat"){
                    var last=current.Lines.Last(x=>x.Item1=="user").Item2;
                    current.Context.Add(new Dictionary<string,string>{{"role","user"},{"content",last}});
                    current.Context.Add(new Dictionary<string,string>{{"role","assistant"},{"content",text}});
                    Light("Dot",true);
                }
                if(talking && audio!=null){try{audio.SpeakAsync(text);}catch{Status("No pude reproducir el audio.");}}
                break;
            case "error": terminal=true;sendSpoken=false;Line("error",text);break;
            case "ask":
                if(!actionGranted || work==null)break;
                object answer;
                if(d.ContainsKey("files")){
                    int[] selected=Choose(json.ConvertToType<string[]>(d["files"]),Convert.ToInt32(d["count"]));
                    answer=new {token=Get(d,"token"),selected=selected};
                }else{
                    var ok=MessageBox.Show("Autoriza solo si reconoces esta acción y su destino.\n\n"+text,
                        "Lumbre · Confirmar acción", MessageBoxButton.YesNo,MessageBoxImage.Question,MessageBoxResult.No)==MessageBoxResult.Yes;
                    answer=new {token=Get(d,"token"),ok=ok};
                }
                try{work.StandardInput.WriteLine(json.Serialize(answer));work.StandardInput.Flush();}catch{}
                break;
        }
    }
    int[] Choose(string[] files,int count){
        var dialog=new Window{Title="Lumbre · Revisar descargas",Width=548,Height=488,WindowStartupLocation=WindowStartupLocation.CenterScreen,
            Background=Color("#191A20"),Foreground=Brushes.White,FontFamily=w.FontFamily,FontSize=14,Icon=w.Icon};
        dialog.Resources.MergedDictionaries.Add(w.Resources);
        var panel=new DockPanel{Margin=new Thickness(22)};
        var heading=new TextBlock{Text="Revisa los archivos",FontSize=23,FontWeight=FontWeights.SemiBold};
        var hint=new TextBlock{Text="Se hará un clic por archivo en la página visible. El navegador debe guardar en Descargas sin abrir los archivos. Los enlaces pueden usar Internet.",
            TextWrapping=TextWrapping.Wrap,Foreground=Color("#C0C3CE"),Margin=new Thickness(0,8,0,15)};
        var all=new CheckBox{Content="Todos los enlaces",Foreground=Brushes.White,IsChecked=count==0 || count==files.Length,Margin=new Thickness(0,0,0,12)};
        foreach(var t in new FrameworkElement[]{heading,hint,all}){DockPanel.SetDock(t,Dock.Top);panel.Children.Add(t);}
        var buttons=new DockPanel{Margin=new Thickness(0,15,0,0)};
        var ok=new Button{Content="Descargar",Foreground=Brushes.Black,Background=Color("#FF995B")};
        var cancel=new Button{Content="Cancelar",IsCancel=true,Margin=new Thickness(0,0,8,0)};
        var status=new TextBlock{VerticalAlignment=VerticalAlignment.Center,FontSize=13};
        DockPanel.SetDock(ok,Dock.Right);DockPanel.SetDock(cancel,Dock.Right);
        buttons.Children.Add(ok);buttons.Children.Add(cancel);buttons.Children.Add(status);
        DockPanel.SetDock(buttons,Dock.Bottom);panel.Children.Add(buttons);
        var list=new StackPanel();var checks=new List<CheckBox>();
        Action update=delegate{
            int n=checks.Count(c=>c.IsChecked==true);
            status.Text=n+" de "+files.Length+(count>0?" · solicitados "+count:"");
            ok.IsEnabled=n>0 && (count==0 || n==count);
        };
        foreach(string name in files){
            var cb=new CheckBox{Content=new TextBlock{Text=name,TextWrapping=TextWrapping.Wrap},IsChecked=all.IsChecked,Foreground=Brushes.White,Margin=new Thickness(0,5,14,6)};
            cb.Click+=delegate{update();};checks.Add(cb);list.Children.Add(cb);
        }
        panel.Children.Add(new ScrollViewer{Content=list,VerticalScrollBarVisibility=ScrollBarVisibility.Auto});
        all.Click+=delegate{foreach(var c in checks)c.IsChecked=all.IsChecked;update();};
        ok.Click+=delegate{dialog.DialogResult=true;};update();dialog.Content=panel;
        var timer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(55)};
        timer.Tick+=delegate{timer.Stop();if(dialog.IsVisible)dialog.Close();};timer.Start();
        bool yes=dialog.ShowDialog()==true;timer.Stop();
        return yes?Enumerable.Range(0,files.Length).Where(i=>checks[i].IsChecked==true).ToArray():null;
    }
    void Snapshot(string file){
        w.Measure(new Size(1152,766));w.Arrange(new Rect(0,0,1152,766));w.UpdateLayout();
        var view=w.Content as Grid;
        view.Measure(new Size(1152,766));view.Arrange(new Rect(0,0,1152,766));view.UpdateLayout();
        var bmp=new RenderTargetBitmap(1152,766,96,96,PixelFormats.Pbgra32);bmp.Render(view);
        var encoder=new PngBitmapEncoder();encoder.Frames.Add(BitmapFrame.Create(bmp));
        using(var stream=File.Create(file))encoder.Save(stream);
    }
    int CheckChat(string file){
        var frame=new DispatcherFrame();
        var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(80)};
        var elapsed=Stopwatch.StartNew();
        Health();
        input.Text="Calcula 21 más 24. Contesta en español con cifras.";
        Submit();
        timer.Tick+=delegate{if((work==null && health==null) || elapsed.Elapsed.TotalSeconds>55)frame.Continue=false;};
        timer.Start();Dispatcher.PushFrame(frame);timer.Stop();
        if(file!=null)Snapshot(file);
        CloseJob(work);CloseJob(health);
        return terminal && current.Context.Count==2 && current.Context[1]["content"].Contains("45") ? 0:3;
    }
    [STAThread] static int Main(string[] args){
        try{
            var app=new Application();
            var ui=new Lumbre();ui.Init();
            if(args.Length>0 && args[0]=="--prueba-perfiles")return ui.CheckProfiles(args.Length>1?args[1]:null);
            if(args.Length>0 && args[0]=="--prueba-permisos")return ui.CheckPermissions(args.Length>1?args[1]:null);
            if(args.Length>0 && args[0]=="--prueba-dictado")return ui.CheckDictation();
            if(args.Length>0 && args[0]=="--prueba-llamada")return ui.CheckCall(args.Length>1?args[1]:null);
            if(args.Length>0 && args[0]=="--prueba-proyectos")return ui.CheckProjects(args.Length>1?args[1]:null);
            if(args.Length>0 && args[0]=="--prueba-proyecto-voz"){
                ui.testingPermissions=ui.testVoiceProject=true;
                return ui.CheckCall(args.Length>1?args[1]:null);
            }
            if(args.Length>0 && args[0]=="--prueba-orden-voz"){
                ui.testingPermissions=true;
                return ui.CheckCall(args.Length>1?args[1]:null);
            }
            if(args.Length>0 && args[0]=="--prueba")return ui.CheckChat(args.Length>1?args[1]:null);
            if(args.Length>0 && args[0]=="--check"){
                ui.Select(null,"files");ui.SetMode(true);ui.Select(null,"screen");ui.Select(null,"chat");
                if(args.Length>1)ui.Snapshot(args[1]);
                if(ui.live || ui.mode!="chat")return 2;
                return 0;
            }
            bool first;
            using(var single=new System.Threading.Mutex(true,@"Local\Lumbre-Ventana-Control-"+Environment.UserName,out first)){
                if(!first){
                    foreach(var p in Process.GetProcessesByName(Process.GetCurrentProcess().ProcessName)){
                        if(p.Id!=Process.GetCurrentProcess().Id && p.MainWindowHandle!=IntPtr.Zero && p.MainWindowTitle=="Lumbre · Chat, voz y control"){
                            ShowWindow(p.MainWindowHandle,9);SetForegroundWindow(p.MainWindowHandle);break;
                        }
                    }
                    return 0;
                }
                ui.w.Title="Lumbre · Chat, voz y control";
                return app.Run(ui.w);
            }
        }catch(Exception ex){
            if(args.Length>0)File.WriteAllText(Path.Combine(root,"diagnostico.txt"),ex.ToString());
            else MessageBox.Show(ex.Message,"Lumbre · No se pudo iniciar");
            return 1;
        }
    }
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr hwnd,int mode);
    [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr hwnd);
}
