using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text.RegularExpressions;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;

partial class Lumbre {
    void SetupProjects(){
        On("ProjectFree",delegate{
            if(work!=null || inCall)return;
            if(String.IsNullOrWhiteSpace(input.Text) && current.ProjectStage=="plan"){
                ProjectSubmit("Desde cero");
                return;
            }
            if(String.IsNullOrWhiteSpace(input.Text))input.Text="Crea un proyecto desde cero en Python para ";
            else if(!Regex.IsMatch(input.Text,@"\b(desde (cero|0)|sin plantillas?)\b",RegexOptions.IgnoreCase))
                input.Text=input.Text.TrimEnd()+" · Desde cero";
            input.CaretIndex=input.Text.Length;
            input.Focus();
        });
        On("ProjectCommit",delegate{
            if(current.ProjectStage=="plan")ProjectSubmit("Crear archivos");
            else if(current.ProjectStage=="resume")ProjectSubmit("Reanudar proyecto "+current.ProjectFolder);
        });
        On("ProjectList",delegate{ProjectSubmit("Mis proyectos");});
        On("ProjectTest",delegate{if(current.Testable)ProjectSubmit("Probar y corregir");});
        On("ProjectOpen",delegate{
            if(work!=null || inCall || !Regex.IsMatch(current.ProjectFolder,@"\A[0-9a-f]{12}\z"))return;
            try{
                string path=home;
                foreach(var child in new[]{".lumbre","proyectos","proyecto_"+current.ProjectFolder}){
                    path=Path.Combine(path,child);
                    if(!Directory.Exists(path) || (File.GetAttributes(path)&FileAttributes.ReparsePoint)!=0)
                        throw new IOException();
                }
                Process.Start(new ProcessStartInfo(path){UseShellExecute=true});
            }catch{Status("No pude abrir la carpeta local del proyecto.");}
        });
    }
    void ProjectSubmit(string command){
        if(work!=null || inCall)return;
        Mute();Line("user",command);Start(mode,command);
    }
    void ProjectButtons(){
        bool show=current.ProjectStage=="plan" || current.ProjectStage=="resume";
        Btn("ProjectCommit").Content=current.ProjectStage=="resume"?"Reanudar":"Crear archivos";
        Btn("ProjectCommit").Visibility=Vis(show);
        Btn("ProjectOpen").Visibility=Vis(current.ProjectFolder!="");
        Btn("ProjectTest").Visibility=Vis(current.Testable && current.ProjectStage=="ready");
        Btn("ProjectFree").Visibility=Vis(mode=="projects" && !show && current.ProjectStage!="clarify" ||
            current.ProjectStage=="plan" && !Regex.IsMatch(current.Project,@"\b(desde (cero|0)|sin plantillas?)\b",RegexOptions.IgnoreCase));
        El<WrapPanel>("ProjectTools").Visibility=Vis(!inCall && (mode=="projects" || (mode=="chat" && (show || current.ProjectFolder!=""))));
    }
    void ClearProject(){
        if(current==null)return;
        current.Project=current.ProjectFolder=current.ProjectStage="";
        current.Testable=false;
        ProjectButtons();
    }
    void ProjectEvent(Dictionary<string,object> d){
        current.Project=Get(d,"ref");
        current.ProjectStage=Get(d,"stage");
        current.ProjectFolder=Get(d,"folder");
        current.Testable=d.ContainsKey("lab") && d["lab"] is bool && (bool)d["lab"];
        if(Get(d,"text")!="")Line("project",Get(d,"text"));
        ProjectButtons();
    }
    void RenderProject(string value){
        var box=new Border{CornerRadius=new CornerRadius(13),BorderThickness=new Thickness(1),BorderBrush=Color("#414147"),
          Background=Color("#1F2126"),Padding=new Thickness(18,15,18,16),Margin=new Thickness(0,5,0,14)};
        var stack=new StackPanel();
        bool saved=value.StartsWith("Proyecto ");
        var header=new DockPanel();
        var pill=new Border{CornerRadius=new CornerRadius(9),Background=Color(saved?"#203830":"#39291F"),
            Padding=new Thickness(9,3,9,3),Child=new TextBlock{Text=saved?"EN DISCO":"VISTA PREVIA",
            Foreground=Color(saved?"#86E3BC":"#FFAE77"),FontSize=11,FontWeight=FontWeights.SemiBold}};
        DockPanel.SetDock(pill,Dock.Right);header.Children.Add(pill);
        header.Children.Add(new TextBlock{Text=saved?"Archivos del proyecto":"Plan del proyecto",
            FontSize=18,FontWeight=FontWeights.SemiBold,Foreground=Color("#FAFAFB")});
        stack.Children.Add(header);
        foreach(string raw in value.Split('\n')){
            string line=raw.Trim();
            if(line=="")continue;
            bool step=Regex.IsMatch(line,@"^\d+\. ");
            bool done=line.StartsWith("✓");
            if(step){
                int dot=line.IndexOf('.');
                var row=new Grid{Margin=new Thickness(0,10,0,1)};
                row.ColumnDefinitions.Add(new ColumnDefinition{Width=new GridLength(32)});
                row.ColumnDefinitions.Add(new ColumnDefinition());
                row.Children.Add(new Border{Background=Color("#433024"),HorizontalAlignment=HorizontalAlignment.Left,
                    VerticalAlignment=VerticalAlignment.Top,Height=23,Width=23,CornerRadius=new CornerRadius(12),
                    Child=new TextBlock{Text=line.Substring(0,dot),FontSize=12,FontWeight=FontWeights.SemiBold,
                    Foreground=Color("#FFAB73"),HorizontalAlignment=HorizontalAlignment.Center,VerticalAlignment=VerticalAlignment.Center}});
                var label=new TextBlock{Text=line.Substring(dot+2),VerticalAlignment=VerticalAlignment.Center,TextWrapping=TextWrapping.Wrap,
                    Foreground=Color("#E2E4EB"),FontSize=14,LineHeight=20};
                Grid.SetColumn(label,1);row.Children.Add(label);stack.Children.Add(row);
            }else{
                bool heading=line=="Criterios de aceptación";
                stack.Children.Add(new TextBlock{Text=line,TextWrapping=TextWrapping.Wrap,FontSize=heading?14:13,
                  Foreground=Color(heading?"#FFAB73":done?"#86E3BC":"#BBC0CC"),Margin=new Thickness(0,heading?14:6,0,0),
                  FontWeight=heading?FontWeights.SemiBold:FontWeights.Normal});
            }
        }
        box.Child=stack;thread.Children.Add(box);
    }
    int CheckProjects(string file){
        testingPermissions=true;
        Select(null,"projects");
        Action wait=delegate{
            var frame=new DispatcherFrame();
            var watch=Stopwatch.StartNew();
            var tick=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(100)};
            tick.Tick+=delegate{if(work==null || watch.Elapsed.TotalSeconds>15)frame.Continue=false;};
            tick.Start();Dispatcher.PushFrame(frame);tick.Stop();
        };
        if(file!=null)Snapshot(Path.ChangeExtension(file,"inicio.png"));
        input.Text="Crea un proyecto en Python para guardar turnos del taller en JSON, buscar por cliente y añadir pruebas.";
        Submit();wait();
        if(work!=null || current.ProjectStage!="plan" || current.Project=="" || actionSeen)return 13;
        Btn("ProjectFree").RaiseEvent(new RoutedEventArgs(Button.ClickEvent));wait();
        if(work!=null || current.ProjectStage!="plan" || !current.Project.Contains("Desde cero") ||
            !current.Lines.Exists(x=>x.Item1=="project" && x.Item2.Contains("logica.py")) || actionSeen)return 15;
        if(file!=null){
            Snapshot(file);
            var scroll=El<ScrollViewer>("Scroll");
            var card=(FrameworkElement)thread.Children[thread.Children.Count-2];
            scroll.ScrollToVerticalOffset(card.TranslatePoint(new Point(0,0),thread).Y-5);
            Snapshot(file);
            Busy(true);
            Event(json.Serialize(new {kind="activity",text="consultas.py",value=2,total=7,
                check="Validar estructura y releer el contenido guardado",
                steps=new[]{"logica.py","datos.py","consultas.py","principal.py","pruebas.py","REVISION.md","LEEME.md"}}));
            Snapshot(Path.ChangeExtension(file,"pasos.png"));
            if(El<ProgressBar>("StepBar").Value!=2 || El<Border>("LiveTask").Visibility!=Visibility.Visible)return 16;
            Event(json.Serialize(new {kind="paused",paused=true}));
            if(!pausedTask || Btn("PauseTask").Content.ToString()!="Reanudar")return 17;
            Event(json.Serialize(new {kind="paused",paused=false}));
            Busy(false);
            if(pausedTask || El<Border>("LiveTask").Visibility!=Visibility.Collapsed)return 18;
        }
        ProjectSubmit("Crear archivos");wait();
        bool ok=work==null && terminal && actionSeen && !actionGranted && current.ProjectFolder=="" &&
            current.Lines[current.Lines.Count-1].Item2.Contains("cancelada");
        Event(json.Serialize(new {kind="project",stage="ready",lab=true,folder="012345abcdef",text="",@ref="012345abcdef"}));
        if(Btn("ProjectTest").Visibility!=Visibility.Visible)return 19;
        Btn("ProjectTest").RaiseEvent(new RoutedEventArgs(Button.ClickEvent));wait();
        if(work!=null || !terminal || !actionSeen || actionGranted || !current.Lines[current.Lines.Count-1].Item2.Contains("Cancelé"))return 20;
        CloseJob(work);CloseJob(health);
        return ok?0:14;
    }
}
