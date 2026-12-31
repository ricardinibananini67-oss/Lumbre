using System;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Linq;
using System.Diagnostics;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;

internal class Paquete {
    internal static string PerfilPrueba;
    readonly string padre, enlace;
    const string Marca=".lumbre-instalacion";
    public readonly string Carpeta;
    public string App { get {return Path.Combine(Carpeta,"LumbreActual.exe");} }
    public bool Presente {get{return File.Exists(Path.Combine(Carpeta,Marca));}}
    public Paquete(string local,string escritorio) {
        padre=Path.GetFullPath(Path.Combine(local,"Programs"));
        Carpeta=Path.Combine(padre,"Lumbre");
        enlace=Path.Combine(escritorio,"Lumbre.lnk");
    }
    public static Stream Recurso(string nombre) {
        var s=Assembly.GetExecutingAssembly().GetManifestResourceStream(nombre);
        if(s==null)throw new InvalidDataException("Falta un componente del instalador.");
        return s;
    }
    static string Suma(Stream s){
        using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(s)).Replace("-","");
    }
    static void SinEnlaces(string ruta){
        if((File.GetAttributes(ruta)&FileAttributes.ReparsePoint)!=0)
            throw new IOException("La ruta contiene un enlace. Se canceló la operación.");
    }
    IEnumerable<string> Archivos(string carpeta){
        SinEnlaces(carpeta);
        foreach(var archivo in Directory.EnumerateFiles(carpeta)){SinEnlaces(archivo);yield return archivo;}
        foreach(var d in Directory.EnumerateDirectories(carpeta))foreach(var f in Archivos(d))yield return f;
    }
    static void Extraer(Stream contenido, string carpeta) {
        string raiz=Path.GetFullPath(carpeta)+Path.DirectorySeparatorChar;
        using(var z=new ZipArchive(contenido,ZipArchiveMode.Read,true)){
            foreach(var entrada in z.Entries) {
                string nombre=entrada.FullName.Replace('/',Path.DirectorySeparatorChar);
                string destino=Path.GetFullPath(Path.Combine(carpeta,nombre));
                if(!destino.StartsWith(raiz,StringComparison.OrdinalIgnoreCase)||nombre.Contains(":")||Path.IsPathRooted(nombre))
                    throw new InvalidDataException("Ruta no admitida dentro del paquete.");
                if(entrada.Name.Length==0)continue;
                string archivo=destino.Length>=240 && !destino.StartsWith(@"\\") ? @"\\?\"+destino : destino;
                Directory.CreateDirectory(Path.GetDirectoryName(archivo));
                using(var data=entrada.Open())using(var file=new FileStream(archivo,FileMode.CreateNew,FileAccess.Write))data.CopyTo(file);
            }
        }
    }
    void ComprobarInstalada() {
        if(!Presente)throw new IOException("La carpeta de destino ya existe y no pertenece a este instalador. Se conservó intacta.");
        SinEnlaces(Carpeta);
        string marca=Path.Combine(Carpeta,Marca);
        SinEnlaces(marca);
        var lista=File.ReadAllLines(marca);
        if(lista.Length<3||lista[0]!="Lumbre-Windows-x64-v1"||!lista.Contains("LumbreActual.exe"))throw new InvalidDataException("Instalación sin identificar.");
        var permitidos=new HashSet<string>(lista.Skip(1),StringComparer.OrdinalIgnoreCase);
        foreach(string archivo in Archivos(Carpeta)){
            if(archivo!=marca&&!permitidos.Contains(archivo.Substring(Carpeta.Length+1)))
                throw new IOException("Hay archivos adicionales en la carpeta de la aplicación. Guárdalos fuera antes de continuar.");
        }
        foreach(var p in Process.GetProcessesByName("LumbreActual")){
            using(p){
                string ruta="";
                try{ruta=p.MainModule.FileName;}catch{}
                if(String.Equals(ruta,App,StringComparison.OrdinalIgnoreCase))throw new IOException("Cierra esta instalación de Lumbre y vuelve a intentarlo.");
            }
        }
    }
    string Temporal(){return Path.Combine(padre,".lub-"+Guid.NewGuid().ToString("N").Substring(0,12));}
    void Limpiar(string d){
        if(!Directory.Exists(d))return;
        var full=Path.GetFullPath(d);
        if(!String.Equals(Path.GetDirectoryName(full),padre,StringComparison.OrdinalIgnoreCase)
            || !System.Text.RegularExpressions.Regex.IsMatch(Path.GetFileName(full),@"^\.lub-[a-f0-9]{12}$"))
            throw new IOException("Ruta de mantenimiento no válida.");
        SinEnlaces(padre);
        foreach(var archivo in Archivos(full)){}
        Directory.Delete(full,true);
    }
    static void Probar(string root,string exe,string args, bool controlador){
        var info=new ProcessStartInfo(Path.Combine(root,exe),args){WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true,
          WindowStyle=ProcessWindowStyle.Hidden,RedirectStandardOutput=true,RedirectStandardError=true};
        if(PerfilPrueba!=null){
            info.EnvironmentVariables["USERPROFILE"]=PerfilPrueba;
            info.EnvironmentVariables["LOCALAPPDATA"]=PerfilPrueba;
            info.EnvironmentVariables["APPDATA"]=PerfilPrueba;
        }
        string salida="";
        using(var p=new Process{StartInfo=info}){
            p.OutputDataReceived+=delegate(object o,DataReceivedEventArgs e){if(e.Data!=null)salida+=e.Data;};
            p.ErrorDataReceived+=delegate{};
            p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();
            if(!p.WaitForExit(60000)){try{p.Kill();}catch{}throw new TimeoutException("La prueba de inicio tardó demasiado.");}
            p.WaitForExit();
            if(p.ExitCode!=0|| (controlador&&(!salida.Contains("\"kind\": \"check\"") || !salida.Contains("\"kind\": \"health\""))))
                throw new InvalidDataException("Falló la prueba de "+(controlador?"control local.":"la interfaz."));
        }
    }
    public static void Verificar(string root){
        Probar(root,"LumbreActual.exe","--check",false);
        Probar(root,@"motor-local\python.exe","-B -X utf8 lumbre.py --check",true);
    }
    bool Enlace(bool crear) {
        if(!crear && !File.Exists(enlace))return true;
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link=shell.CreateShortcut(enlace);
        try {
            if(File.Exists(enlace)&&!String.Equals((string)link.TargetPath,App,StringComparison.OrdinalIgnoreCase))return false;
            if(crear){
                link.TargetPath=App;link.WorkingDirectory=Carpeta;link.Description="Lumbre · Asistente local";link.Save();
                return File.Exists(enlace);
            }
            File.Delete(enlace);return true;
        }finally{Marshal.FinalReleaseComObject(link);Marshal.FinalReleaseComObject(shell);}
    }
    public string Instalar(bool acceso, Action<int,string> paso){
        Directory.CreateDirectory(padre);SinEnlaces(padre);
        if(Directory.Exists(Carpeta))ComprobarInstalada();
        string etapa=Temporal(),respaldo=Temporal();
        Directory.CreateDirectory(etapa);
        try {
            paso(8,"Verificando la integridad del paquete…");
            using(var s=Recurso("Lumbre.zip")){
                if(Suma(s)!=Datos.SHA)throw new InvalidDataException("La comprobación del paquete falló.");
                s.Position=0;Extraer(s,etapa);
            }
            paso(23,"Instalando el motor de escritorio y el laboratorio…");
            foreach(var nombre in new[]{"python","motor","laboratorio","wasmtime"}){
                string archivo=Path.Combine(etapa,"componentes",nombre+".zip");
                using(var s=File.OpenRead(archivo))Extraer(s,Path.Combine(etapa,nombre=="python"||nombre=="motor"?"motor-local":@"dependencias\lab"));
                File.Delete(archivo);
            }
            paso(66,"Comprobando la interfaz y el controlador…");
            Verificar(etapa);
            var lista=Archivos(etapa).Select(f=>f.Substring(etapa.Length+1)).ToList();
            lista.Insert(0,"Lumbre-Windows-x64-v1");
            File.WriteAllLines(Path.Combine(etapa,Marca),lista,Encoding.UTF8);
            paso(88,"Guardando la instalación…");
            if(Directory.Exists(Carpeta)){ComprobarInstalada();Directory.Move(Carpeta,respaldo);}
            try {Directory.Move(etapa,Carpeta);}
            catch { if(Directory.Exists(respaldo)&&!Directory.Exists(Carpeta))Directory.Move(respaldo,Carpeta);throw;}
            string estado="Interfaz y controlador verificados.";
            if(Directory.Exists(respaldo))try{Limpiar(respaldo);}catch{estado+=" La versión anterior quedó en la carpeta de programas.";}
            if(acceso)try{if(!Enlace(true))estado+=" Se conservó el acceso existente. Abre la carpeta de instalación.";}
                catch{estado+=" No se pudo crear el acceso directo. Abre la carpeta de instalación.";}
            return estado;
        } finally {if(Directory.Exists(etapa))Limpiar(etapa);}
    }
    public void Quitar(){
        SinEnlaces(padre);ComprobarInstalada();string anterior=Temporal();
        Directory.Move(Carpeta,anterior);
        try{Enlace(false);}finally{Limpiar(anterior);}
    }
}
