using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Media.Imaging;

class Instalador {
    Window w;
    bool ocupado, instalado, comparando;
    Equipo pc=new Equipo();
    Paquete paquete;
    T El<T>(string n) where T:FrameworkElement {return (T)w.FindName(n);}
    void Txt(string n,string s){El<TextBlock>(n).Text=s;}
    Button Boton(string n){return El<Button>(n);}
    void Estado(int v,string s){El<ProgressBar>("Barra").Value=v;Txt("Estado",s);}
    void Avance(int v,string s){w.Dispatcher.Invoke(new Action(delegate{Estado(v,s);}));}
    void Abrir(string ruta) {
        try{Process.Start(new ProcessStartInfo(ruta){UseShellExecute=true});}
        catch{Txt("Estado","No se pudo abrir el recurso. Consulta la guía de instalación.");}
    }
    void Acciones(){
        Boton("Principal").IsEnabled=!ocupado && pc.X64 && (instalado || pc.Disco>=.6);
        Boton("Quitar").Visibility=paquete.Presente&&!instalado?Visibility.Visible:Visibility.Collapsed;
        Boton("Quitar").IsEnabled=!ocupado;
        Boton("Modelos").IsEnabled=File.Exists(pc.Lms)&&!comparando&&!ocupado;
        Boton("Salir").IsEnabled=!ocupado;
        Boton("Principal").Content=instalado?"Abrir Lumbre":paquete.Presente?"Reinstalar":"Instalar Lumbre";
        Boton("Salir").Content=instalado?"Cerrar":"Cancelar";
        foreach(var n in new[]{"Voz","Acceso"})El<CheckBox>(n).IsEnabled=!ocupado&&!instalado;
    }
    async void Comparar() {
        comparando=true;Acciones();Txt("Informe","Calculando memoria sin cargar los modelos…");
        try{Txt("Informe",await Task.Run(()=>pc.Comparar()));}
        catch{Txt("Informe","LM Studio no respondió. Comprueba que su herramienta de línea de comandos esté disponible.");}
        finally {comparando=false;Acciones();}
    }
    async void Ejecutar(bool quitar) {
        if(ocupado)return;
        if(instalado){Abrir(paquete.App);w.Close();return;}
        if(quitar&&MessageBox.Show(w,"Se quitarán la aplicación y su acceso. Se conservarán los proyectos, preferencias, memoria y voz de este usuario.",
            "¿Desinstalar Lumbre?",MessageBoxButton.YesNo,MessageBoxImage.Question,MessageBoxResult.No)!=MessageBoxResult.Yes)return;
        ocupado=true;Acciones();
        bool acceso=El<CheckBox>("Acceso").IsChecked==true;
        try{
            if(quitar) {
                Estado(15,"Quitando la aplicación…");
                await Task.Run(()=>paquete.Quitar());
                Txt("Titulo","Instalar en este equipo");Estado(0,"Lumbre se desinstaló. Se conservaron tus datos locales.");
            }else{
                string mensaje=await Task.Run(()=>paquete.Instalar(acceso,Avance));
                instalado=true;Txt("Titulo","Lumbre ya está instalada");
                Estado(100,mensaje);
                Boton("Web").Content="Abrir carpeta";
                if(El<CheckBox>("Voz").IsChecked==true)Abrir(Path.Combine(paquete.Carpeta,"Preparar voz.bat"));
            }
        }catch(Exception ex){Estado(0,"No se completó la operación. "+ex.Message);}
        finally{ocupado=false;Acciones();}
    }
    void Ventana(Paquete p) {
        paquete=p;
        using(var x=Paquete.Recurso("Vista.xaml"))w=(Window)XamlReader.Load(x);
        Txt("Version","v"+Edicion.Version);
        w.Title="Instalar Lumbre v"+Edicion.Version;
        w.MaxHeight=Math.Max(480,SystemParameters.WorkArea.Height-24);
        w.Closing+=delegate(object sender,System.ComponentModel.CancelEventArgs e){e.Cancel=ocupado;};
        Boton("Principal").Click+=delegate{Ejecutar(false);};
        Boton("Quitar").Click+=delegate{Ejecutar(true);};
        Boton("Salir").Click+=delegate{w.Close();};
        Boton("Modelos").Click+=delegate{Comparar();};
        Boton("Web").Click+=delegate{Abrir(instalado?paquete.Carpeta:"https://lmstudio.ai/download");};
        pc.Leer(p.Carpeta);
        Txt("Titulo",p.Presente?"Administrar Lumbre":"Instalar en este equipo");
        Txt("Destino",@"En tu perfil de Windows   ·   %LOCALAPPDATA%\Programs\Lumbre");
        Txt("Cpu",pc.CPU);
        Txt("Ram",String.Format("{0:F1} GiB de RAM   ·   {1:F1} GiB disponibles   ·   {2:F1} GiB de disco libres",pc.Ram,pc.Libre,pc.Disco));
        Txt("Gpu",pc.GPU);
        Txt("Video",pc.Vram.ToString("F1")+" GiB de vídeo dedicados   ·   "+(pc.Avx?"AVX2 disponible":"AVX2 sin confirmar"));
        Txt("Capacidad",!pc.Avx?"Verifica AVX2 antes de usar LM Studio en este equipo.":("En RAM      "+Equipo.Rango(pc.ParaRam())+
            Environment.NewLine+"En GPU      "+(pc.ParaGPU()>0?Equipo.Rango(pc.ParaGPU()):"Usa la estimación en RAM")));
        Txt("Motor","El chat y la planificación con IA requieren LM Studio y un modelo descargado.");
        Txt("Requisito",File.Exists(pc.Lms)?"Herramienta de LM Studio detectada. Elige un modelo en Configuración de Lumbre.":"No se detectó la herramienta de LM Studio. Instala y abre LM Studio antes de usar el chat. Puedes instalar Lumbre ahora.");
        Estado(0,!pc.X64?"Se requiere Windows x64.":pc.Disco<.6?"Libera al menos 600 MiB de disco.":!pc.Avx?"LM Studio para Windows x64 requiere AVX2. Comprueba el procesador.":"Instalación para tu usuario. La voz y los modelos se preparan por separado.");
        Acciones();
    }
    void Foto(string ruta) {
        w.WindowStartupLocation=WindowStartupLocation.Manual;w.ShowActivated=false;w.ShowInTaskbar=false;
        w.Left=-10000;w.Top=-10000;w.Show();w.UpdateLayout();
        int ancho=(int)w.ActualWidth, alto=(int)w.ActualHeight;
        var img=new RenderTargetBitmap(ancho,alto,96,96,PixelFormats.Pbgra32);img.Render(w);w.Hide();
        var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(img));
        using(var file=File.Create(ruta))png.Save(file);
    }
    static void Exigir(bool v,string error){if(!v)throw new Exception(error);}
    int Ensayo() {
        var raiz=Path.Combine(Path.GetTempPath(),"Prueba Lumbre "+Guid.NewGuid().ToString("N").Substring(0,8));
        Paquete.PerfilPrueba=raiz;
        Directory.CreateDirectory(raiz);
        var registro=Path.Combine(raiz,"resultado.txt");
        Action<string> log=s=>File.AppendAllText(registro,s+Environment.NewLine,Encoding.UTF8);
        try {
            var p=new Paquete(raiz,raiz);
            Ventana(p);log(pc.Resumen());
            Exigir(El<TextBlock>("Version").Text=="v"+System.Reflection.Assembly.GetExecutingAssembly().GetName().Version.ToString(3),"Versión en la ventana");
            Foto(Path.Combine(raiz,"instalador.png"));
            Exigir(Equipo.Tamano(0,false)=="sin estimación" && Equipo.Tamano(6.25,false)=="8B"&&Equipo.Tamano(6.25,true)=="4B","Estimador");
            if(File.Exists(pc.Lms))try{log(pc.Comparar());}catch(Exception e){log("Estimación externa no disponible. "+e.GetType().Name);}
            Directory.CreateDirectory(p.Carpeta);
            bool protegida=false;
            try{p.Instalar(false,(n,s)=>{});}catch(IOException){protegida=true;}
            Exigir(protegida,"Destino existente sin proteger");
            Directory.Delete(p.Carpeta,false);
            log("Destino ajeno protegido.");
            log(p.Instalar(true,(n,s)=>log(s)));
            string acceso=Path.Combine(raiz,"Lumbre.lnk");
            Exigir(File.Exists(acceso)&&p.Presente,"Acceso o marca");
            Exigir(FileVersionInfo.GetVersionInfo(p.App).ProductVersion==Edicion.Version,"Versión de la aplicación");
            log("Versión verificada en interfaz, instalador y aplicación: "+Edicion.Version);
            Paquete.Verificar(p.Carpeta);log("Arranque final y acceso correctos.");
            string extra=Path.Combine(p.Carpeta,"ajeno.txt");
            File.WriteAllText(extra,"prueba");
            protegida=false;try{p.Quitar();}catch(IOException){protegida=true;}
            Exigir(protegida&&File.Exists(extra),"Contenido ajeno");
            File.Delete(extra);
            File.Delete(Path.Combine(p.Carpeta,"Ojos.exe"));
            log(p.Instalar(true,(n,s)=>{}));
            Exigir(File.Exists(Path.Combine(p.Carpeta,"Ojos.exe")),"Reparación");
            Paquete.Verificar(p.Carpeta);log("Reparación y reinstalación correctas.");
            p.Quitar();
            Exigir(!Directory.Exists(p.Carpeta)&&!File.Exists(acceso),"Desinstalación");
            log("Desinstalación correcta.");return 0;
        }catch(Exception ex){log(ex.ToString());return 1;}
    }
    [STAThread] static int Main(string[] args) {
        AppContext.SetSwitch("Switch.System.IO.UseLegacyPathHandling",false);
        AppContext.SetSwitch("Switch.System.IO.BlockLongPaths",false);
        bool prueba=args.Length==1&&args[0]=="--ensayo";
        try{
            var app=new Application();
            var ui=new Instalador();
            if(prueba)return ui.Ensayo();
            bool primero;
            using(var bloqueo=new Mutex(true,@"Local\Lumbre-Instalador-x64",out primero)){
                if(!primero){MessageBox.Show("El instalador ya está abierto.");return 2;}
                ui.Ventana(new Paquete(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory)));
                app.Run(ui.w);
            }
            return 0;
        }catch(Exception ex){if(!prueba)MessageBox.Show("Error al abrir el instalador. "+ex.Message,"Lumbre");return 1;}
    }
}
