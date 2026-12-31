// Lumbre. Consulta local de elementos visibles. No pulsa botones ni escribe.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Windows;
using System.Windows.Automation;
using System.Web.Script.Serialization;

class Lectura {
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr ctx);
    static string Id(string text) {
        using (var h = SHA256.Create())
            return Convert.ToBase64String(h.ComputeHash(Encoding.UTF8.GetBytes(text)));
    }
    static string Value(AutomationElement el) {
        object pattern;
        if (!el.TryGetCurrentPattern(ValuePattern.Pattern, out pattern)) return "";
        return ((ValuePattern)pattern).Current.Value ?? "";
    }
    static bool OnLink(AutomationElement link, Point point) {
        var current = AutomationElement.FromPoint(point);
        for (int i=0; i<6 && current!=null; ++i) {
            if (Automation.Compare(current, link)) return true;
            current = TreeWalker.RawViewWalker.GetParent(current);
        }
        return false;
    }
    static object Read() {
        var hwnd = GetForegroundWindow();
        var win = AutomationElement.FromHandle(hwnd);
        var proc = Process.GetProcessById(win.Current.ProcessId).ProcessName.ToLowerInvariant();
        if (proc!="chrome" && proc!="msedge" && proc!="firefox" && proc!="brave")
            throw new InvalidOperationException("Pon el navegador al frente.");
        var docs = win.FindAll(TreeScope.Descendants,
            new AndCondition(new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Document),
                new PropertyCondition(AutomationElement.IsOffscreenProperty,false)));
        if (docs.Count!=1) throw new InvalidOperationException("Necesito una sola página visible.");
        var doc = docs[0];
        var area = Rect.Intersect(win.Current.BoundingRectangle, doc.Current.BoundingRectangle);
        if (area.IsEmpty) throw new InvalidOperationException("La página está oculta.");
        var links = new List<object>();
        var pageUrl = Value(doc);
        var page = Id(hwnd.ToString()+"\n"+String.Join(".",doc.GetRuntimeId())+"\n"+pageUrl+"\n"+doc.Current.Name);
        var candidates = doc.FindAll(TreeScope.Descendants, new AndCondition(
            new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Hyperlink),
            new PropertyCondition(AutomationElement.IsOffscreenProperty,false)));
        foreach (AutomationElement el in candidates) {
            if (!el.Current.IsEnabled) continue;
            var rect = Rect.Intersect(area,el.Current.BoundingRectangle);
            if (rect.IsEmpty || rect.Width<6 || rect.Height<6) continue;
            string name = el.Current.Name.Trim();
            if (name.Length==0 || name.Length>240) continue;
            Uri uri;
            if (!Uri.TryCreate(Value(el),UriKind.Absolute,out uri) ||
                !(uri.Scheme=="https" || uri.Scheme=="http") || uri.UserInfo.Length!=0) continue;
            var point = new Point(Math.Floor(rect.Left+rect.Width/2), Math.Floor(rect.Top+rect.Height/2));
            if (!OnLink(el,point)) continue;
            // No conservar ni transmitir la URL. La huella diferencia dos destinos homónimos.
            string basename = Uri.UnescapeDataString(uri.AbsolutePath.Substring(uri.AbsolutePath.LastIndexOf('/')+1));
            links.Add(new {label=name, file=basename,
                            id=Id(uri.GetLeftPart(UriPartial.Query)), x=(int)point.X, y=(int)point.Y});
        }
        if (GetForegroundWindow()!=hwnd || pageUrl!=Value(doc))
            throw new InvalidOperationException("Cambió la ventana durante la lectura.");
        return new {page=page, hwnd=hwnd.ToInt64(), links=links,
                    x=(int)(area.Left+area.Width*0.6),y=(int)(area.Top+area.Height*0.7)};
    }
    [MTAThread]
    static int Main(string[] args) {
        Console.OutputEncoding = new UTF8Encoding(false);
        try {
            if (args.Length==1 && args[0]=="--check") { Console.WriteLine(typeof(AutomationElement).Name); return 0; }
            try { SetProcessDpiAwarenessContext(new IntPtr(-4)); }
            catch (EntryPointNotFoundException) { SetProcessDPIAware(); }
            Console.WriteLine(new JavaScriptSerializer().Serialize(Read()));
            return 0;
        } catch (Exception err) {
            Console.Error.WriteLine(err is InvalidOperationException ? err.Message : "No se pudo identificar la página.");
            return 1;
        }
    }
}
