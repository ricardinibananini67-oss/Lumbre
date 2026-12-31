// Lector de controles visibles de Windows. Sin Invoke, SetValue ni inyección.
using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Automation;
using System.Web.Script.Serialization;
using E=System.Windows.Automation.AutomationElement;
using Windows.Media.Ocr;
using Windows.Graphics.Imaging;

class Ojos {
    static OcrEngine ocr;
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(long xy);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr hwnd,uint relation);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern IntPtr FindWindow(string cls,string name);
    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr ctx);
    static JavaScriptSerializer json=new JavaScriptSerializer();
    static bool Is(E node,E ancestor,bool skipDocs){
        for(int i=0;i<24 && node!=null;i++){
            if(Automation.Compare(node,ancestor))return true;
            if(skipDocs && node.Current.ControlType==ControlType.Document)return false;
            node=TreeWalker.RawViewWalker.GetParent(node);
        }
        return false;
    }
    static string Value(E el){
        object p;
        if(el.Current.IsPassword)return "";
        if(el.TryGetCurrentPattern(ValuePattern.Pattern,out p))return ((ValuePattern)p).Current.Value??"";
        if(el.TryGetCurrentPattern(TextPattern.Pattern,out p))return ((TextPattern)p).DocumentRange.GetText(4096);
        return "";
    }
    static Condition Eq(AutomationProperty p, object v){return new PropertyCondition(p,v);}
    static string Norm(string s){return s.Trim().ToLowerInvariant();}
    static object TextWindow(E win,IntPtr h,string proc,string target){
        if(GetForegroundWindow()!=h)return null;
        var focused=E.FocusedElement;
        if(focused!=null && focused.Current.IsPassword)return new {blocked=true};
        string title=win.Current.Name.Trim();
        if(target=="titulo")return new {proc,title,hwnd=h.ToInt64()};
        var r=win.Current.BoundingRectangle;
        if(target=="texto"){
            var labels=win.FindAll(TreeScope.Descendants,new AndCondition(Eq(E.IsOffscreenProperty,false),
                Eq(E.IsPasswordProperty,false),Eq(E.ControlTypeProperty,ControlType.Text)));
            var content=new StringBuilder();
            foreach(E item in labels){
                var info=item.Current;
                if(!r.IntersectsWith(info.BoundingRectangle))continue;
                var name=info.Name.Trim();
                if(name.Length>0)content.AppendLine(name.Substring(0,Math.Min(360,name.Length)));
                if(content.Length>=1200)break;
            }
            if(GetForegroundWindow()!=h)return null;
            return new {proc,title,hwnd=h.ToInt64(),text=content.ToString().Trim()};
        }
        if(target!="ocr" || r.IsEmpty || r.Width<24 || r.Height<24)return null;
        int left=(int)Math.Max(0,r.Left),top=(int)Math.Max(0,r.Top);
        int width=Math.Min(1920,(int)Math.Min(r.Right,GetSystemMetrics(0))-left);
        int height=Math.Min(1080,(int)Math.Min(r.Bottom,GetSystemMetrics(1))-top);
        if(width<24 || height<24 || GetForegroundWindow()!=h)return null;
        using(var image=new System.Drawing.Bitmap(width,height,System.Drawing.Imaging.PixelFormat.Format32bppArgb))
        using(var g=System.Drawing.Graphics.FromImage(image)){
            g.CopyFromScreen(left,top,0,0,image.Size);
            if(GetForegroundWindow()!=h)return null;
            var text=ReadImage(image);
            if(GetForegroundWindow()!=h || String.IsNullOrWhiteSpace(text))return null;
            return new {proc,title,hwnd=h.ToInt64(),text=text.Substring(0,Math.Min(1500,text.Length))};
        }
    }
    static string ReadImage(System.Drawing.Bitmap image){
            int width=image.Width,height=image.Height;
            var bits=image.LockBits(new System.Drawing.Rectangle(0,0,width,height),System.Drawing.Imaging.ImageLockMode.ReadOnly,image.PixelFormat);
            byte[] bytes=new byte[bits.Stride*height];
            Marshal.Copy(bits.Scan0,bytes,0,bytes.Length);
            image.UnlockBits(bits);
            if(ocr==null)ocr=OcrEngine.TryCreateFromUserProfileLanguages();
            if(ocr==null)return null;
            using(var writer=new Windows.Storage.Streams.DataWriter()){
                writer.WriteBytes(bytes);
                using(var bitmap=SoftwareBitmap.CreateCopyFromBuffer(writer.DetachBuffer(),BitmapPixelFormat.Bgra8,width,height,BitmapAlphaMode.Ignore)){
                    var op=ocr.RecognizeAsync(bitmap);
                    while(op.Status==Windows.Foundation.AsyncStatus.Started)System.Threading.Thread.Sleep(12);
                    return op.GetResults().Text.Trim();
                }
            }
    }
    [DllImport("user32.dll")] static extern int GetSystemMetrics(int index);
    static object SearchCard(E win,IntPtr h,string proc,string target){
        if(proc!="searchhost" && proc!="searchapp")return null;
        var r=win.Current.BoundingRectangle;
        int left=(int)r.Left,top=(int)r.Top;
        if(r.Width<400 || r.Width>3000 || r.Height<200)return null;
        int width=(int)(r.Width*.52),height=Math.Min(550,(int)(r.Height*.65));
        using(var image=new System.Drawing.Bitmap(width,height,System.Drawing.Imaging.PixelFormat.Format32bppArgb))
        using(var g=System.Drawing.Graphics.FromImage(image)){
            g.CopyFromScreen(left,top,0,0,image.Size);
            var bits=image.LockBits(new System.Drawing.Rectangle(0,0,width,height),System.Drawing.Imaging.ImageLockMode.ReadOnly,image.PixelFormat);
            byte[] bytes=new byte[bits.Stride*height];
            Marshal.Copy(bits.Scan0,bytes,0,bytes.Length);
            image.UnlockBits(bits);
            if(ocr==null)ocr=OcrEngine.TryCreateFromUserProfileLanguages();
            if(ocr==null)return null;
            var writer=new Windows.Storage.Streams.DataWriter();
            writer.WriteBytes(bytes);
            using(var bitmap=SoftwareBitmap.CreateCopyFromBuffer(writer.DetachBuffer(),BitmapPixelFormat.Bgra8,width,height,BitmapAlphaMode.Ignore)){
                var op=ocr.RecognizeAsync(bitmap);
                while(op.Status==Windows.Foundation.AsyncStatus.Started)System.Threading.Thread.Sleep(12);
                var result=op.GetResults();
                var lines=result.Lines;
                for(int i=0;i<lines.Count;i++){
                    var n=Norm(lines[i].Text);
                    if(n!=target || i==0 || i+1>=lines.Count)continue;
                    if(!Regex.IsMatch(Norm(lines[i-1].Text),@"^(mejor coincidencia|best match|coincidencia principal)$"))continue;
                    if(!Regex.IsMatch(Norm(lines[i+1].Text),@"^(aplicación|aplicacion|app|aplicación de escritorio)$"))continue;
                    var word=lines[i].Words[0].BoundingRect;
                    int x=left+(int)(word.X+word.Width/2),y=top+(int)(word.Y+word.Height/2);
                    if(GetForegroundWindow()!=h || GetAncestor(WindowFromPoint(((long)y<<32)|(uint)x),2)!=h)return null;
                    return new {hwnd=h.ToInt64(),proc,x,y};
                }
            }
        }
        return null;
    }
    // Solo se devuelve la presencia de un enlace visible. El título y el
    // contenido de la página nunca se pasan al planificador ni autorizan clics.
    static object Video(E win,IntPtr h,string proc){
        var doc=win.FindFirst(TreeScope.Descendants,new AndCondition(
            Eq(E.ControlTypeProperty,ControlType.Document),Eq(E.IsOffscreenProperty,false)));
        if(doc==null)return null;
        var links=doc.FindAll(TreeScope.Descendants,new AndCondition(
            Eq(E.ControlTypeProperty,ControlType.Hyperlink),Eq(E.IsOffscreenProperty,false)));
        foreach(E link in links){
            try{
                var c=link.Current;
                if(!c.IsEnabled || c.IsPassword || c.Name.Trim().Length<4)continue;
                var rect=Rect.Intersect(c.BoundingRectangle,doc.Current.BoundingRectangle);
                if(rect.IsEmpty || rect.Width<20 || rect.Height<8)continue;
                Uri dest;
                if(!Uri.TryCreate(Value(link),UriKind.Absolute,out dest) || dest.Scheme!="https" ||
                  (dest.Host!="www.youtube.com" && dest.Host!="youtube.com") || !dest.IsDefaultPort ||
                  dest.UserInfo!="" || !(dest.AbsolutePath=="/watch" && Regex.IsMatch(dest.Query,@"[?&]v=[A-Za-z0-9_-]{11}(&|$)") ||
                     Regex.IsMatch(dest.AbsolutePath,@"^/shorts/[A-Za-z0-9_-]{11}$")))continue;
                var point=new Point(rect.Left+rect.Width/2,rect.Top+rect.Height/2);
                if(!Is(E.FromPoint(point),link,false))continue;
                if(GetForegroundWindow()!=h)return null;
                return new {hwnd=h.ToInt64(),proc,video=true};
            }catch(ElementNotAvailableException){}catch(InvalidOperationException){}
        }
        return null;
    }
    static object Observe(string op, string target){
        if(op=="procesos"){
            // Solo se consultan los nombres de proceso incluidos en la lista local.
            var ids=new System.Collections.Generic.List<int>();
            foreach(var name in target.Split(',')){
                if(!Regex.IsMatch(name,@"^[a-z0-9 ._-]{1,48}$"))continue;
                foreach(var p in Process.GetProcessesByName(name)){
                    try{ids.Add(p.Id);}catch(InvalidOperationException){}finally{p.Dispose();}
                }
            }
            return new {ids=ids.ToArray()};
        }
        var fg=GetForegroundWindow();
        var h=op=="barra"?FindWindow("Shell_TrayWnd",null):fg;
        if(h==IntPtr.Zero)return null;
        var win=E.FromHandle(h);
        var proc=Process.GetProcessById(win.Current.ProcessId).ProcessName.ToLowerInvariant();
        long hwnd=h.ToInt64();
        if(proc=="applicationframehost" && Regex.IsMatch(win.Current.Name,@"^(Calculadora|Calculator)$"))proc="calculatorapp";
        if(op=="lectura")return TextWindow(win,h,proc,target);
        if(op=="frente"){
            return new {hwnd,proc};
        }
        bool calc=proc=="calculatorapp"||proc=="calculator"||proc=="calc";
        if((op=="calcbutton"||op=="calcdisplay") && !calc)return null;
        bool browser=proc=="chrome"||proc=="msedge"||proc=="brave"||proc=="firefox";
        if(op=="video")return browser ? Video(win,h,proc) : null;
        if(op=="barra" && proc!="explorer")return null;
        if((op=="busqueda"||op=="resultado") && proc!="searchhost" && proc!="searchapp" && proc!="startmenuexperiencehost")return null;
        if((op=="url" || op=="pestana" || op=="invitado") && !browser)return null;
        if(op=="resultado")return SearchCard(win,h,proc,target);
        if(op=="editor" && proc!="notepad" && proc!="arduino ide" && proc!="code")return null;
        Condition cond=Eq(E.IsOffscreenProperty,false);
        if(op=="url")cond=new AndCondition(cond,Eq(E.ControlTypeProperty,ControlType.Edit));
        if(op=="pestana")cond=new AndCondition(cond,Eq(E.ControlTypeProperty,ControlType.Button));
        if(op=="invitado"){
            // No buscar el botón Invitado dentro de páginas abiertas en una sesión.
            var barraNativa=win.FindFirst(TreeScope.Descendants,Eq(E.ClassNameProperty,"OmniboxViewViews"));
            if(barraNativa!=null)return null;
            cond=new AndCondition(cond,Eq(E.AutomationIdProperty,"browseAsGuestButton"));
        }
        if(op=="editor")cond=new AndCondition(cond,new OrCondition(Eq(E.ControlTypeProperty,ControlType.Document),Eq(E.ControlTypeProperty,ControlType.Edit)));
        var els=win.FindAll(TreeScope.Descendants,cond);
        var focused=E.FocusedElement;
        object candidate=null;
        int score=0;
        foreach(E el in els){
            try{
                var cur=el.Current;
                if(!cur.IsEnabled||cur.IsPassword)continue;
                var r=Rect.Intersect(cur.BoundingRectangle,win.Current.BoundingRectangle);
                if(r.IsEmpty||r.Width<5||r.Height<5)continue;
                var n=Norm(cur.Name);var id=Norm(cur.AutomationId);var cls=Norm(cur.ClassName);
                var ty=cur.ControlType;
                int rank=0;
                switch(op){
                case "calcbutton":
                    if(ty==ControlType.Button && id==target &&
                       Regex.IsMatch(id,@"^(num[0-9]|plus|equal)button$"))rank=2;
                    break;
                case "calcdisplay":
                    if(id=="calculatorresults"||id=="displayvalue")rank=2;
                    break;
                case "barra":
                    if(target=="buscar" && id=="searchbutton")rank=2;
                    if(target=="inicio" && id=="startbutton")rank=2;
                    if(ty==ControlType.Button && (n==target || n.StartsWith(target+" - ") || n.StartsWith(target+", ") || n.StartsWith(target+" (") || n.StartsWith(target+" anclad") || n.StartsWith(target+" pinned") || n.StartsWith(target+" -"))) rank=Math.Max(rank,1);
                    break;
                case "busqueda":
                    if(ty==ControlType.Edit && id=="searchtextbox" && cur.HasKeyboardFocus){
                        return new {hwnd,proc,focus=true,value=Value(el).TrimEnd('\r','\n')};
                    }
                    if(ty==ControlType.Edit && (n.Contains("buscar")||n.Contains("search")||id.Contains("search")))rank=2;
                    break;
                case "invitado":
                    if(proc=="chrome" && ty==ControlType.Button && id=="browseasguestbutton" &&
                       (n.Contains("invitado") || n.Contains("guest")))rank=2;
                    break;
                case "pestana":
                    if((n.StartsWith("nueva pestaña")||n.StartsWith("new tab")||id=="newtabbutton") && Is(el,win,true))rank=2;
                    break;
                case "url":
                    if((cls.Contains("omnibox")||id=="urlbar-input"||n.StartsWith("barra de direcciones")||n.StartsWith("address and search")||n.StartsWith("busca en google o escribe una url")) && Is(el,win,true))rank=2;
                    break;
                case "editor":
                    if(proc=="notepad" && (cls.Contains("richedit")||ty==ControlType.Document))rank=2;
                    if(proc!="notepad" && (n.Contains("editor content")||n.Contains("contenido del editor")||cls.Contains("inputarea")) && !n.Contains("terminal"))rank=2;
                    break;
                }
                if(rank==0||rank<score)continue;
                var pt=new Point(Math.Floor(r.Left+r.Width/2),Math.Floor(r.Top+r.Height/2));
                var focus=cur.HasKeyboardFocus || (focused!=null && Is(focused,el,false));
                bool hit=GetAncestor(WindowFromPoint(((long)pt.Y<<32)|(uint)pt.X),2)==h &&
                         (op=="barra" || Is(E.FromPoint(pt),el,false));
                if(!hit && !(op=="url" && focus) && op!="calcdisplay")continue;
                string v=op=="calcdisplay"?cur.Name:(op=="url"||op=="busqueda"||op=="editor")?Value(el):"";
                if(op=="editor"){
                    object pat;
                    if(!el.TryGetCurrentPattern(ValuePattern.Pattern,out pat) && !el.TryGetCurrentPattern(TextPattern.Pattern,out pat))continue;
                }
                if(v.Length>4096)v=v.Substring(0,4096);
                if(rank==score){candidate=null;continue;}
                score=rank;
                candidate=new {hwnd,proc,x=(int)pt.X,y=(int)pt.Y,focus,value=v,hit,
                               name=op=="url"?cur.Name:"",control=op=="url"?id:"",native=op=="url"?cls:""};
            }catch(ElementNotAvailableException){}catch(InvalidOperationException){}
        }
        if(GetForegroundWindow()!=fg)return null;
        return candidate;
    }
    [MTAThread] static void Main(string[] args){
        Console.OutputEncoding=new UTF8Encoding(false);
        try{ SetProcessDpiAwarenessContext(new IntPtr(-4)); }catch(EntryPointNotFoundException){}
        Console.InputEncoding=new UTF8Encoding(false);
        if(args.Length==1 && args[0]=="--prueba-ocr"){
            using(var img=new System.Drawing.Bitmap(800,120,System.Drawing.Imaging.PixelFormat.Format32bppArgb))
            using(var g=System.Drawing.Graphics.FromImage(img))
            using(var font=new System.Drawing.Font("Segoe UI",32)){
                g.Clear(System.Drawing.Color.White);
                g.DrawString("Lumbre 4826",font,System.Drawing.Brushes.Black,16,16);
                g.Flush();Console.WriteLine(ReadImage(img));
            }
            return;
        }
        bool loop=args[0]=="--tarea";
        do{
            if(loop){
                string line=Console.ReadLine();
                if(line==null)return;
                args=line.Split('\t');
            }
            try{ Console.WriteLine(json.Serialize(Observe(args[0],args.Length>1?Norm(args[1]):""))); }
            catch(Exception){Console.WriteLine("null");}
            Console.Out.Flush();
        }while(loop);
    }
}
