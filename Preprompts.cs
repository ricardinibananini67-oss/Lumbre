using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Media;
using System.Windows.Threading;

partial class Lumbre {
    public sealed class Settings {
        public int version {get;set;}
        public string nombre {get;set;}
        public string modelo {get;set;}
        public Dictionary<string,Dictionary<string,string>> perfiles {get;set;}
        public Dictionary<string,string> modelos {get;set;}
        public Dictionary<string,string> titulos {get;set;}
        public Dictionary<string,string> ayuda {get;set;}
        public Dictionary<string,string> @base {get;set;}
        public string[] orden {get;set;}
        public int limite {get;set;}
        public int contexto_tokens {get;set;}
        public int respuesta_tokens {get;set;}
        public string aviso {get;set;}
    }
    Settings preferences,editing;
    const string visionKey="qwen/qwen3-vl-4b";
    string selectedKey="base",lastOrigin="",displayName="Lumbre";
    string prefsPath=Path.Combine(home,".lumbre","perfiles.json");
    Popup modelMenu;
    Process catalogProcess;
    bool editingNow,quiet;
    TextBox PrefInput(string id){return El<TextBox>(id);}
    string Label(string id){
        if(preferences!=null && preferences.modelos.ContainsKey(id))return preferences.modelos[id];
        return id==visionKey?"Qwen3 VL 4B":id;
    }
    void SetupPreferences(){
        modelMenu=new Popup{PlacementTarget=Btn("ModelSelect"),Placement=PlacementMode.Bottom,StaysOpen=false,
            AllowsTransparency=true,VerticalOffset=4,PopupAnimation=PopupAnimation.Fade};
        On("PreferencesButton",OpenPreferences);
        On("CancelPrefs",DismissPreferences);
        On("PrefsClose",DismissPreferences);
        On("SavePrefs",SavePreferences);
        On("Defaults",delegate{
            SetEditor(editing.@base[selectedKey]);
            ChangeText();
        });
        On("ModelSelect",ShowModels);
        On("TokenSettings",EditTokens);
        PrefInput("EditPrompt").TextChanged+=delegate{if(editingNow && !quiet)ChangeText();};
        PrefInput("Alias").TextChanged+=delegate{if(editingNow && !quiet)Dirty();};
        PrefInput("EditPrompt").GotKeyboardFocus+=delegate{El<Border>("PrefsEditor").BorderBrush=Color("#965F3D");};
        PrefInput("EditPrompt").LostKeyboardFocus+=delegate{El<Border>("PrefsEditor").BorderBrush=Color("#4B4E59");};
        w.Deactivated+=delegate{modelMenu.IsOpen=false;};
        w.Closing+=delegate{CloseJob(catalogProcess);};
        w.Loaded+=delegate{ReadCatalog();};
    }
    void ReadCatalog(){
        if(catalogProcess!=null || closing || editingNow)return;
        try{
            var p=new Process{StartInfo=Info("--catalogo")};
            catalogProcess=p;
            p.OutputDataReceived+=delegate(object o,DataReceivedEventArgs ev){
                if(ev.Data==null)return;
                Later(delegate{
                    if(editingNow)return;
                    try{
                        var d=json.Deserialize<Dictionary<string,object>>(ev.Data);
                        if(Get(d,"kind")!="catalogo")return;
                        preferences=json.ConvertToType<Settings>(d["config"]);
                        UpdateLabels();
                    }catch{Status("No se pudo cargar el catálogo local.");}
                });
            };
            p.EnableRaisingEvents=true;
            p.Exited+=delegate{Later(delegate{p.WaitForExit();catalogProcess=null;p.Dispose();});};
            p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();
        }catch{catalogProcess=null;Status("No pude consultar los modelos locales.");}
    }
    void UpdateLabels(){
        displayName=preferences.nombre;
        Txt("DisplayName").Text=displayName;
        Txt("DisplayName").ToolTip=displayName;
        Txt("CallName").Text="Llamada con "+displayName;
        Txt("ModelLabel").Text=Label(preferences.modelo);
        Txt("ModelLabel").ToolTip=Label(preferences.modelo)+" · "+preferences.modelo;
        if(mode=="chat")Txt("Placeholder").Text="Escríbele a "+displayName+"…";
        if(!String.IsNullOrEmpty(preferences.aviso))Status(preferences.aviso);
    }
    string Source(Dictionary<string,object> d){
        string tipo=Get(d,"origin"), model=Label(Get(d,"selected")),perfil=Get(d,"profile");
        string tail=perfil.Length>0?" · "+perfil:"";
        if(tipo=="modelo")return model+tail;
        if(tipo=="vision")return "Pantalla · Qwen3 VL 4B"+(Get(d,"selected")==visionKey?"":" · Plan con "+model)+tail;
        if(tipo=="mixto")return model+tail+" · Control de Windows";
        return "Control de Lumbre";
    }
    void OpenPreferences(){
        if(work!=null || inCall || editingNow)return;
        if(preferences==null){Status("Consultando LM Studio. Vuelve a abrir Preprompts en un momento.");ReadCatalog();return;}
        Mute();choices.IsOpen=false;
        editing=json.Deserialize<Settings>(json.Serialize(preferences));
        editingNow=true;quiet=true;selectedKey="base";
        El<Border>("Sidebar").IsEnabled=false;
        El<Grid>("MainPanel").IsEnabled=false;
        El<Grid>("Preferences").Visibility=Visibility.Visible;
        PrefInput("Alias").Text=editing.nombre;
        PrefInput("EditPrompt").MaxLength=editing.limite;
        quiet=false;
        RefreshEditor();
        Txt("PrefsMessage").Text=String.IsNullOrEmpty(editing.aviso)?"Cada modelo conserva sus propios perfiles en este equipo.":editing.aviso;
        Btn("ModelSelect").Focus();
    }
    void DismissPreferences(){
        if(!editingNow)return;
        modelMenu.IsOpen=false;
        editingNow=false;editing=null;
        El<Grid>("Preferences").Visibility=Visibility.Collapsed;
        El<Border>("Sidebar").IsEnabled=true;
        El<Grid>("MainPanel").IsEnabled=true;
        input.Focus();
    }
    void ShowModels(){
        var list=new StackPanel();
        var button=Btn("ModelSelect");
        foreach(var entry in editing.modelos){
            string id=entry.Key;
            bool active=id==editing.modelo;
            var child=new StackPanel();
            child.Children.Add(new TextBlock{Text=(active?"✓  ":"")+entry.Value,TextWrapping=TextWrapping.Wrap,
                Foreground=Color(active?"#FFB078":"#F1F1F6"),FontWeight=FontWeights.SemiBold});
            child.Children.Add(new TextBlock{Text=id==visionKey?"Texto y visión":"Texto · visión con Qwen3 VL",
                Foreground=Color("#B6B8C3"),Margin=new Thickness(0,3,0,0),FontSize=12});
            var row=new Button{Style=(Style)w.FindResource(typeof(Button)),Content=child,ToolTip=id,
                HorizontalContentAlignment=HorizontalAlignment.Stretch,Padding=new Thickness(12,9,12,9),
                Background=Color(active?"#3D2D26":"Transparent")};
            row.Click+=delegate{modelMenu.IsOpen=false;editing.modelo=id;RefreshEditor();Dirty();};
            list.Children.Add(row);
        }
        modelMenu.Child=new Border{Background=Color("#282A31"),BorderBrush=Color("#535660"),BorderThickness=new Thickness(1),
            Width=button.ActualWidth,MaxHeight=244,CornerRadius=new CornerRadius(10),Padding=new Thickness(6),
            Child=new ScrollViewer{Content=list,VerticalScrollBarVisibility=ScrollBarVisibility.Auto,HorizontalScrollBarVisibility=ScrollBarVisibility.Disabled}};
        modelMenu.IsOpen=true;
    }
    Dictionary<string,string> Custom(){
        if(!editing.perfiles.ContainsKey(editing.modelo))editing.perfiles.Add(editing.modelo,new Dictionary<string,string>());
        return editing.perfiles[editing.modelo];
    }
    void SetEditor(string text){
        quiet=true;
        PrefInput("EditPrompt").Text=text;
        PrefInput("EditPrompt").CaretIndex=0;
        quiet=false;
        Counts();
    }
    void Counts(){
        Txt("EditCount").Text=PrefInput("EditPrompt").Text.Length+" / "+editing.limite;
        Txt("EditState").Text=Custom().ContainsKey(selectedKey)?"Personalizado":"Predeterminado";
    }
    void Dirty(){
        Txt("PrefsMessage").Text="Cambios sin guardar. Se aplicarán a la siguiente petición.";
    }
    void EditTokens(){
        if(!editingNow)return;
        var dlg=new Window{Owner=w,Title="Lumbre · Tokens y contexto",Width=470,SizeToContent=SizeToContent.Height,
            WindowStartupLocation=WindowStartupLocation.CenterOwner,ResizeMode=ResizeMode.NoResize,
            Background=Color("#202227"),Foreground=Color("#ECECF1")};
        var body=new StackPanel{Margin=new Thickness(24)};
        dlg.Content=body;
        body.Children.Add(new TextBlock{Text="Tokens y contexto",FontSize=22,FontWeight=FontWeights.SemiBold,Margin=new Thickness(0,0,0,10)});
        body.Children.Add(new TextBlock{Text="Ajustes comunes para todos los modelos. Se aplican en la siguiente petición.",
            TextWrapping=TextWrapping.Wrap,Foreground=Color("#B9BDC9"),Margin=new Thickness(0,0,0,14)});
        Func<string,int,TextBox> field=delegate(string title,int value){
            body.Children.Add(new TextBlock{Text=title,Margin=new Thickness(0,8,0,5)});
            var box=new TextBox{Text=value.ToString(),MaxLength=5,Padding=new Thickness(10,7,10,7),
                Background=Color("#292B32"),Foreground=Color("#ECECF1"),CaretBrush=System.Windows.Media.Brushes.White};
            body.Children.Add(box);return box;
        };
        var context=field("Contexto total · 2.048 a 32.768 tokens",editing.contexto_tokens);
        var response=field("Respuesta máxima · 128 a 8.192 tokens",editing.respuesta_tokens);
        body.Children.Add(new TextBlock{Text="El contexto incluye instrucciones, historial y respuesta. Un contexto mayor consume más memoria. La respuesta debe dejar al menos 512 tokens libres.",
            TextWrapping=TextWrapping.Wrap,Foreground=Color("#B9BDC9"),Margin=new Thickness(0,12,0,8)});
        var message=new TextBlock{Foreground=Color("#FFA36A"),TextWrapping=TextWrapping.Wrap};
        body.Children.Add(message);
        var buttons=new StackPanel{Orientation=Orientation.Horizontal,HorizontalAlignment=HorizontalAlignment.Right,Margin=new Thickness(0,10,0,0)};
        var defaults=new Button{Content="Restablecer",Padding=new Thickness(9,6,9,6),Margin=new Thickness(0,0,8,0)};
        defaults.Click+=delegate{context.Text="8192";response.Text="1300";message.Text="";};
        var cancel=new Button{Content="Cancelar",Padding=new Thickness(9,6,9,6),Margin=new Thickness(0,0,8,0),IsCancel=true};
        var apply=new Button{Content="Aplicar",Padding=new Thickness(12,6,12,6),IsDefault=true};
        apply.Click+=delegate{
            int c,r;
            if(!Int32.TryParse(context.Text,out c)||!Int32.TryParse(response.Text,out r)||c<2048||c>32768||r<128||r>8192||r>c-512){
                message.Text="Revisa los rangos y deja 512 tokens de margen.";return;
            }
            editing.contexto_tokens=c;editing.respuesta_tokens=r;dlg.DialogResult=true;Dirty();
        };
        buttons.Children.Add(defaults);buttons.Children.Add(cancel);buttons.Children.Add(apply);
        body.Children.Add(buttons);dlg.ShowDialog();
    }
    void ChangeText(){
        var text=PrefInput("EditPrompt").Text.Replace("\r\n","\n");
        var items=Custom();
        if(text==editing.@base[selectedKey])items.Remove(selectedKey);
        else items[selectedKey]=text;
        Counts();Dirty();RefreshList();
    }
    void RefreshList(){
        var panel=El<StackPanel>("PrefsList");
        panel.Children.Clear();
        var items=Custom();
        foreach(string key in editing.orden){
            string k=key;
            bool active=k==selectedKey;
            var row=new DockPanel();
            if(items.ContainsKey(k)){
                var mark=new TextBlock{Text="●",Foreground=Color("#FF9854"),VerticalAlignment=VerticalAlignment.Center,FontSize=10,ToolTip="Personalizado"};
                DockPanel.SetDock(mark,Dock.Right);row.Children.Add(mark);
            }
            row.Children.Add(new TextBlock{Text=editing.titulos[k],Foreground=Color(active?"#FFB17C":"#D4D5DC"),
                FontWeight=active?FontWeights.SemiBold:FontWeights.Normal});
            var b=new Button{HorizontalContentAlignment=HorizontalAlignment.Stretch,Content=row,Margin=new Thickness(0,0,0,2),
                Background=Color(active?"#402D23":"Transparent"),Padding=new Thickness(11,9,10,9)};
            b.Click+=delegate{selectedKey=k;RefreshEditor();};
            panel.Children.Add(b);
        }
    }
    void RefreshEditor(){
        var items=Custom();
        Txt("EditModelName").Text=editing.modelos[editing.modelo];
        Txt("EditModelName").ToolTip=editing.modelo;
        Txt("PrefsSub").Text=editing.modelo==visionKey?"Este modelo procesa texto y pantalla. Whisper Small se encarga de la voz.":
            "Texto con el modelo elegido. Pantalla con Qwen3 VL. Cambiar de modelo puede tardar unos segundos.";
        Txt("EditTitle").Text=editing.titulos[selectedKey];
        Txt("EditHelp").Text=editing.ayuda[selectedKey];
        RefreshList();
        SetEditor(items.ContainsKey(selectedKey)?items[selectedKey]:editing.@base[selectedKey]);
    }
    void SavePreferences(){
        if(!editingNow)return;
        string nombre=PrefInput("Alias").Text.Trim();
        if(!Regex.IsMatch(nombre,@"^[\p{L}\p{Nd}_ -]{1,20}$")){
            Txt("PrefsMessage").Text="Usa entre 1 y 20 letras, números, espacios, guiones o guiones bajos.";return;
        }
        editing.nombre=nombre;
        var data=new {version=1,nombre=nombre,modelo=editing.modelo,perfiles=editing.perfiles,
            contexto_tokens=editing.contexto_tokens,respuesta_tokens=editing.respuesta_tokens};
        string temp=prefsPath+"."+Guid.NewGuid().ToString("N")+".tmp";
        try{
            Directory.CreateDirectory(Path.GetDirectoryName(prefsPath));
            File.WriteAllText(temp,json.Serialize(data),new UTF8Encoding(false));
            if(File.Exists(prefsPath))File.Replace(temp,prefsPath,prefsPath+".bak",true);
            else File.Move(temp,prefsPath);
        }catch{
            Txt("PrefsMessage").Text="No se pudo guardar. Conservé tus cambios en el editor.";return;
        }finally{try{if(File.Exists(temp))File.Delete(temp);}catch{}}
        preferences=editing;
        preferences.aviso="";
        if(current!=null){
            current.Pending="";
            // Solo conservar referencias a proyectos en disco. El motor vuelve a verificarlos.
            if((current.ProjectStage=="resume" || current.ProjectStage=="ready") &&
               current.Project==current.ProjectFolder && Regex.IsMatch(current.ProjectFolder,@"\A[0-9a-f]{12}\z"))
                ProjectButtons();
            else ClearProject();
        }
        DismissPreferences();UpdateLabels();Health();
        Status("Preprompts guardados para "+Label(preferences.modelo)+".");
    }
    int CheckProfiles(string shot){
        string tempDir=Path.Combine(Path.GetTempPath(),"lumbre-perfiles-"+Guid.NewGuid().ToString("N"));
        prefsPath=Path.Combine(tempDir,"prueba.json");
        try{
            ReadCatalog();
            var frame=new DispatcherFrame();
            var elapsed=Stopwatch.StartNew();
            var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(60)};
            timer.Tick+=delegate{if((preferences!=null && catalogProcess==null)||elapsed.Elapsed.TotalSeconds>15)frame.Continue=false;};
            timer.Start();Dispatcher.PushFrame(frame);timer.Stop();
            if(preferences==null || preferences.orden.Length!=10)return 10;
            OpenPreferences();
            if(shot!=null)Snapshot(shot);
            var original=editing.modelo;
            var alt=editing.modelos.Keys.FirstOrDefault(x=>x!=original);
            PrefInput("Alias").Text="Prueba";
            PrefInput("EditPrompt").Text="Contesta brevemente con acentos.";
            if(alt!=null){
                editing.modelo=alt;RefreshEditor();
                if(PrefInput("EditPrompt").Text=="Contesta brevemente con acentos.")return 11;
                editing.modelo=original;RefreshEditor();
            }
            if(PrefInput("EditPrompt").Text!="Contesta brevemente con acentos.")return 12;
            selectedKey="codigo";RefreshEditor();PrefInput("EditPrompt").Text="Comentarios cortos.";
            SavePreferences();
            if(editingNow || !File.Exists(prefsPath) || Txt("DisplayName").Text!="Prueba")return 13;
            var saved=json.Deserialize<Settings>(File.ReadAllText(prefsPath));
            if(saved.perfiles[original]["codigo"]!="Comentarios cortos.")return 14;
            OpenPreferences();Btn("Defaults").RaiseEvent(new RoutedEventArgs(Button.ClickEvent));SavePreferences();
            if(preferences.perfiles[original].ContainsKey("base") || !File.Exists(prefsPath+".bak"))return 15;
            OpenPreferences();PrefInput("Alias").Text="Otra";DismissPreferences();
            if(displayName!="Prueba")return 16;
            foreach(string stage in new[]{"resume","ready","plan"}){
                bool savedProject=stage!="plan";
                current.ProjectStage=stage;
                current.ProjectFolder=savedProject?"012345abcdef":"";
                current.Project=savedProject?current.ProjectFolder:"borrador pendiente";
                current.Testable=stage=="ready";
                current.Pending="acción anterior";
                OpenPreferences();
                if(alt!=null){editing.modelo=editing.modelo==original?alt:original;RefreshEditor();}
                SavePreferences();
                if(current.Pending!="" || current.ProjectStage!=(savedProject?stage:""))return 17;
                if(stage=="resume" && Btn("ProjectCommit").Content.ToString()!="Reanudar")return 18;
                if(stage=="ready" && Btn("ProjectTest").Visibility!=Visibility.Visible)return 19;
                if(!savedProject && current.Project!="")return 20;
            }
            return 0;
        }finally{
            CloseJob(catalogProcess);CloseJob(health);
            if(File.Exists(prefsPath))File.Delete(prefsPath);
            if(File.Exists(prefsPath+".bak"))File.Delete(prefsPath+".bak");
            if(Directory.Exists(tempDir))Directory.Delete(tempDir);
        }
    }
}
