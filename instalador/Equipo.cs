using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Diagnostics;
using System.Text.RegularExpressions;
using System.Runtime.InteropServices;
using Microsoft.Win32;
using System.Web.Script.Serialization;
using System.Globalization;
using System.Threading.Tasks;

internal class Equipo {
    [StructLayout(LayoutKind.Sequential)]
    struct Memoria {
        public uint tam, carga;
        public ulong total, libre, pagina, librePagina, virt, libreVirt, extendida;
    }
    [DllImport("kernel32.dll")] static extern bool GlobalMemoryStatusEx(ref Memoria m);
    [DllImport("kernel32.dll")] static extern bool IsProcessorFeaturePresent(uint n);
    [DllImport("dxgi.dll")] static extern int CreateDXGIFactory1(ref Guid id, out IntPtr factory);
    [StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
    struct Adaptador {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst=128)] public string nombre;
        public uint fabricante, dispositivo, subsistema, revision;
        public UIntPtr dedicada, sistema, compartida;
        public uint bajo, alto, flags;
    }
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int Enumerar(IntPtr p, uint n, out IntPtr a);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    delegate int Describir(IntPtr p, out Adaptador a);
    static Delegate Metodo(IntPtr p, int n, Type t) {
        return Marshal.GetDelegateForFunctionPointer(Marshal.ReadIntPtr(Marshal.ReadIntPtr(p),n*IntPtr.Size),t);
    }

    public const double GiB=1073741824.0;
    public string CPU="Sin identificar", GPU="Sin gráfica dedicada detectada";
    public double Ram, Libre, Vram, Disco;
    public bool Avx, X64;
    public string Lms=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),@".lmstudio\bin\lms.exe");
    public void Leer(string destino) {
        CPU=Convert.ToString(Registry.GetValue(@"HKEY_LOCAL_MACHINE\HARDWARE\DESCRIPTION\System\CentralProcessor\0","ProcessorNameString",CPU)).Trim();
        X64=String.Equals(Environment.GetEnvironmentVariable("PROCESSOR_ARCHITECTURE"),"AMD64",StringComparison.OrdinalIgnoreCase) && Environment.Is64BitProcess;
        Avx=IsProcessorFeaturePresent(40);
        var m=new Memoria(); m.tam=(uint)Marshal.SizeOf(m);
        if(GlobalMemoryStatusEx(ref m)){Ram=m.total/GiB;Libre=m.libre/GiB;}
        Disco=new DriveInfo(Path.GetPathRoot(destino)).AvailableFreeSpace/GiB;
        // IDXGIFactory1.EnumAdapters1 y DXGI_ADAPTER_DESC1. No sumar RAM compartida ni distintas tarjetas.
        IntPtr fact=IntPtr.Zero;
        try {
            var id=new Guid("770aae78-f26f-4dba-a829-253c83d1b387");
            if(CreateDXGIFactory1(ref id,out fact)<0)return;
            var lista=(Enumerar)Metodo(fact,12,typeof(Enumerar));
            for(uint i=0;i<24;i++){
                IntPtr p;
                if(lista(fact,i,out p)!=0) break;
                try{
                    var desc=(Describir)Metodo(p,10,typeof(Describir));
                    Adaptador a;
                    if(desc(p,out a)<0 || (a.flags&2)!=0)continue;
                    double mVideo=a.dedicada.ToUInt64()/GiB;
                    if(mVideo>Vram){ Vram=mVideo; GPU=a.nombre.Trim(); }
                }finally{Marshal.Release(p);}
            }
        } catch(DllNotFoundException){} catch(EntryPointNotFoundException){}
        finally{ if(fact!=IntPtr.Zero)Marshal.Release(fact); }
    }

    public static string Tamano(double memoria, bool q8){
        double coste=q8?1.08:0.64;
        int max=0;
        foreach(int t in new[]{1,2,3,4,7,8,12,14,20,24,27,32,35,70,72,110,120}){
            if(t*coste<=memoria)max=t;
        }
        return max==0?"sin estimación":max+"B"+(max==120?"+":"");
    }
    public static string Rango(double memoria) {
        return "Q4  "+Tamano(memoria,false)+"     ·     Q8  "+Tamano(memoria,true);
    }
    public double ParaRam(){return Math.Max(0,Ram-Math.Max(4,Ram*.25)-1.5);}
    public double ParaGPU(){return Vram<1?0:Math.Max(0,Vram-Math.Max(1.75,Vram*.2));}
    public string Resumen(){
        return CPU+" | "+Ram.ToString("F1")+" GiB RAM | "+GPU+" "+Vram.ToString("F1")+" GiB VRAM | AVX2 "+Avx+
            " | RAM "+Rango(ParaRam())+" | GPU "+Rango(ParaGPU());
    }
    string Consultar(string args) {
        var info=new ProcessStartInfo(Lms,args){UseShellExecute=false, CreateNoWindow=true, RedirectStandardOutput=true,
            StandardOutputEncoding=Encoding.UTF8,RedirectStandardError=true,RedirectStandardInput=true};
        using(var p=Process.Start(info)){
            p.StandardInput.Close();
            Task<string> texto=p.StandardOutput.ReadToEndAsync();
            Task<string> avisos=p.StandardError.ReadToEndAsync();
            if(!p.WaitForExit(12000)){try{p.Kill();}catch{} throw new TimeoutException();}
            if(p.ExitCode!=0 || !texto.Wait(2000) || !avisos.Wait(2000))throw new InvalidOperationException();
            return args.StartsWith("ls ")?texto.Result:texto.Result+"\n"+avisos.Result;
        }
    }
    public string Comparar() {
        var tabla=new JavaScriptSerializer().Deserialize<List<Dictionary<string,object>>>(Consultar("ls --json"));
        var lineas=new List<string>();
        var vistos=new HashSet<string>();
        foreach(var modelo in tabla) {
            if(!modelo.ContainsKey("modelKey")||!modelo.ContainsKey("type")||Convert.ToString(modelo["type"])!="llm")continue;
            string id=Convert.ToString(modelo["modelKey"]);
            if(!Regex.IsMatch(id,@"^[a-zA-Z0-9][a-zA-Z0-9/_.:@+-]{0,159}$")||!vistos.Add(id))continue;
            if(lineas.Count==12){lineas.Add("Se muestran los primeros doce modelos.");break;}
            try {
                string r=Consultar("load "+id+" --estimate-only --context-length 4096 --yes");
                var nombre=Regex.Match(r,@"(?mi)^Model:\s*([^\r\n]+)");
                if(!nombre.Success || !String.Equals(nombre.Groups[1].Value.Trim(),id,StringComparison.OrdinalIgnoreCase)) {
                    lineas.Add(id+"   ·   identificación ambigua, sin estimación");continue;
                }
                var total=Regex.Match(r,@"Estimated Total Memory:\s*([0-9.,]+\s*[MGT]i?B)",RegexOptions.IgnoreCase);
                var gpu=Regex.Match(r,@"Estimated GPU Memory:\s*([0-9.,]+\s*[MGT]i?B)",RegexOptions.IgnoreCase);
                lineas.Add(id+"   ·   "+(total.Success?"Total "+total.Groups[1].Value:"sin estimación")+
                    (gpu.Success?"   ·   GPU "+gpu.Groups[1].Value:""));
            }catch{lineas.Add(id+"   ·   estimación no disponible");}
        }
        return lineas.Count>0?String.Join(Environment.NewLine,lineas):"No se encontraron modelos locales. Descarga un modelo en LM Studio.";
    }
}
