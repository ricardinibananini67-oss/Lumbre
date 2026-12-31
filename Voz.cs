using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Linq;
using System.Speech.Synthesis;
using System.Speech.AudioFormat;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;

partial class Lumbre {
    // La captura y la reproducción no se superponen. Cada turno conserva el chat actual.
    bool inCall, muted, priorSpeech, testCall, testVoiceProject;
    int completedVoice, failedTurns;
    double level;
    string phrase, response, failure;
    Prompt playback;
    readonly Stopwatch elapsedCall=new Stopwatch();
    readonly DispatcherTimer clockCall=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(75)};
    DispatcherTimer nextTurn;
    // Un único reconocedor por llamada. No sale del proceso un audio de micrófono.
    void StartRecognition(string next){
        bool persistent=next=="listen";
        var p=persistent?voice:null;
        bool fresh=p==null || p.HasExited;
        if(fresh){
            string folder=Path.Combine(root,"voz");
            var info=new ProcessStartInfo(Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA"),@"Lumbre\Voz-v1\motor\Scripts\python.exe"),
                "-I -B -u -X utf8 reconocer.py"+(testCall?" --voz-sintetica":"")){
                WorkingDirectory=folder,UseShellExecute=false,CreateNoWindow=true,
                RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,
                StandardOutputEncoding=Encoding.UTF8};
            p=new Process{StartInfo=info};
            if(persistent)voice=p;
            p.OutputDataReceived+=delegate(object sender,DataReceivedEventArgs e){
                Later(delegate{
                    if(e.Data==null){
                        if(voice==p)voice=null;
                        if(work==p)Finish(p);
                        else p.Dispose();
                        return;
                    }
                    if(work!=p || stopped)return;
                    Event(e.Data);
                    if(terminal && inCall && work==p && voice==p)FinishCallJob(p);
                });
            };
        }
        work=p;
        string request=json.Serialize(new {mode=next,sample=testCall?Sample():null});
        if(fresh){p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();}
        p.StandardInput.WriteLine(Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes(request)));
        p.StandardInput.Flush();
    }
    void InitCall(){
        On("Call",BeginCall);
        On("HangUp",delegate{EndCall("Llamada terminada.");});
        On("PauseCall",PauseCall);
        On("Interrupt",InterruptCall);
        clockCall.Tick+=delegate{
            var t=elapsedCall.Elapsed;
            Txt("Duration").Text=t.TotalHours>=1?t.ToString(@"h\:mm\:ss"):t.ToString(@"mm\:ss");
            double pulse=muted && playback==null?.80:1+.055*Math.Sin(t.TotalSeconds*4)+.14*level;
            var transform=(ScaleTransform)El<System.Windows.Shapes.Ellipse>("Aura").RenderTransform;
            transform.ScaleX=transform.ScaleY=pulse;
            level*=.8;
        };
    }
    void State(string name,string detail){
        Txt("CallState").Text=name;
        Status(detail);
        Btn("Interrupt").IsEnabled=playback!=null || (work!=null && job=="reply");
        if(job!="listen" || work==null || muted)
            El<ProgressBar>("Meter").Visibility=Visibility.Collapsed;
    }
    void BeginCall(){
        if(inCall || closing || mode!="chat" || work!=null)return;
        priorSpeech=talking;
        ToggleVoice(true);
        if(audio==null)return;
        inCall=true;muted=false;sendSpoken=false;failedTurns=0;completedVoice=0;
        ProjectButtons();
        Txt("CallMuteLabel").Text="Silenciar";
        Txt("CallMic").Text="\uE720";
        Txt("Duration").Text="00:00";
        Txt("Footer").Text="F8 para silenciar o reactivar    ·    Esc para colgar    ·    Permisos de la barra lateral";
        El<Border>("Phone").Visibility=Visibility.Visible;
        El<Border>("Composer").Visibility=Visibility.Collapsed;
        Content();Busy(true);
        elapsedCall.Restart();clockCall.Start();
        Btn("PauseCall").Focus();
        Listen();
    }
    void NoNextTurn(){
        if(nextTurn!=null){nextTurn.Stop();nextTurn=null;}
    }
    void ScheduleListen(int delay){
        NoNextTurn();
        if(!inCall || closing)return;
        if(muted){State("Micrófono silenciado","Pulsa F8 para volver a hablar.");return;}
        var wait=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(delay)};
        wait.Tick+=delegate{wait.Stop();if(nextTurn!=wait)return;nextTurn=null;Listen();};
        nextTurn=wait;wait.Start();
    }
    void Listen(){
        if(!inCall || muted || closing || playback!=null || work!=null)return;
        phrase=null;failure=null;response=null;
        Start("listen","");
        if(inCall)State("Conectando el micrófono","Espera a que aparezca «Escuchando».");
    }
    void Detach(){
        NoNextTurn();
        var old=work;work=null;
        if(old!=null){
            if(voice==old)voice=null;
            try{old.StandardInput.WriteLine("stop");old.StandardInput.Flush();}catch{}
            CloseJob(old);old.Dispose();
        }
        El<ProgressBar>("Meter").Visibility=Visibility.Collapsed;
    }
    void EndCall(string message){
        if(!inCall)return;
        current.Pending="";
        inCall=false;muted=false;playback=null;
        ClearProject();
        clockCall.Stop();elapsedCall.Stop();
        Mute();Detach();Restore();
        if(voice!=null){var p=voice;voice=null;CloseJob(p);p.Dispose();}
        if(closing)return;
        El<Border>("Phone").Visibility=Visibility.Collapsed;
        El<Border>("Composer").Visibility=Visibility.Visible;
        Content();Busy(false);ToggleVoice(priorSpeech);
        Status(message);input.Focus();
    }
    void PauseCall(){
        if(!inCall)return;
        muted=!muted;
        Txt("CallMuteLabel").Text=muted?"Reactivar":"Silenciar";
        Txt("CallMic").Text=muted?"\uE74F":"\uE720";
        if(muted){
            NoNextTurn();
            if(job=="listen" && work!=null)Detach();
            if(work==null && playback==null)State("Micrófono silenciado","Pulsa F8 para volver a hablar.");
        }else if(playback==null && work==null)Listen();
    }
    void InterruptCall(){
        if(!inCall)return;
        ClearProject();
        current.Pending="";
        playback=null;Mute();Detach();Restore();
        State("Respuesta interrumpida","Preparando el siguiente turno…");ScheduleListen(260);
    }
    bool CallEvent(string kind,string text,Dictionary<string,object> d){
        switch(kind){
            case "level":
                level=Convert.ToDouble(d["value"])/100.0;
                State("Escuchando",text);return false;
            case "status":
                if(job=="reply")State("Pensando",text);
                else if(text.StartsWith("Transcribiendo")){
                    El<ProgressBar>("Meter").Visibility=Visibility.Collapsed;
                    State("Procesando tu voz",text);
                }else Status(text);
                return true;
            case "dictation":phrase=text.Trim();terminal=true;return true;
            case "result":response=text.Trim();terminal=true;return true;
            case "retry":terminal=true;Status(text);return true;
            case "error":terminal=true;failure=text;return true;
            default:return false;
        }
    }
    void FinishCallJob(Process p){
        ClearActivity();
        if(minimized)Restore();
        work=null;
        if(voice!=p){
            try{p.StandardInput.Close();}catch{}
            p.Dispose();
        }
        El<ProgressBar>("Meter").Visibility=Visibility.Collapsed;
        if(!inCall || closing)return;
        if(job=="reply" && actionSeen && (failure!=null || stopped || !terminal)){
            response=stopped?"La tarea se detuvo.":failure??"No pude confirmar el resultado de la tarea.";
            failure=null;stopped=false;terminal=true;
        }
        if(failure!=null || stopped || !terminal){
            string reason=failure??"Se interrumpió el servicio de voz.";
            Line("error",reason);EndCall("Llamada finalizada. "+reason);return;
        }
        if(job=="listen"){
            if(String.IsNullOrWhiteSpace(phrase)){
                if(++failedTurns>=3){EndCall("No distinguí la voz. Revisa el micrófono y vuelve a llamar.");return;}
                State("No entendí la frase","Enseguida vuelvo a escuchar.");ScheduleListen(900);return;
            }
            failedTurns=0;
            Light("VoiceDot",true);
            Line("user",phrase);
            string normalized=phrase.ToLowerInvariant().Trim(' ','.','!',',','¡','?','¿');
            if(new[]{"cuelga la llamada","termina la llamada","finaliza la llamada","lumbre, cuelga","lumbre cuelga"}.Contains(normalized)){
                EndCall("Llamada finalizada por voz.");return;
            }
            Start("reply",phrase);
            if(inCall)State("Pensando","Micrófono en pausa mientras preparo la respuesta.");
            return;
        }
        if(String.IsNullOrWhiteSpace(response)){EndCall("El modelo no respondió.");return;}
        current.Context.Add(new Dictionary<string,string>{{"role","user"},{"content",phrase}});
        current.Context.Add(new Dictionary<string,string>{{"role","assistant"},{"content",response}});
        Line("assistant",response);Light("Dot",true);
        try{
            playback=audio.SpeakAsync(response);
            State(displayName+" está hablando","Pulsa Interrumpir para tomar la palabra.");
        }catch{EndCall("No pude reproducir la respuesta. El texto queda en el chat.");}
    }
    void Spoken(object sender,SpeakCompletedEventArgs e){
        Later(delegate{
            if(!inCall || closing || e.Prompt!=playback || playback==null)return;
            playback=null;
            if(e.Error!=null){EndCall("No pude reproducir la voz de Windows.");return;}
            completedVoice++;
            State("Llamada en curso","Preparando el micrófono…");
            ScheduleListen(350);
        });
    }

    // Prueba desde la ventana sin micrófono, altavoces ni acciones sobre Windows.
    string Sample(){
        if(completedVoice>=2)return "";
        using(var speaker=new SpeechSynthesizer())
        using(var data=new MemoryStream()){
            speaker.SelectVoice(audio.Voice.Name);
            speaker.SetOutputToAudioStream(data,new SpeechAudioFormatInfo(16000,AudioBitsPerSample.Sixteen,AudioChannel.Mono));
            if(testVoiceProject)
                speaker.Speak(completedVoice==0?"Crea un proyecto desde cero en Python para sumar dos números.":"Crea el proyecto.");
            else if(testingPermissions && testCall)
                speaker.Speak(completedVoice==0?"Busca cómo se hacen camarones fritos con queso crema.":"YouTube.");
            else speaker.Speak(job=="voice"?"Puedes abrir YouTube.":completedVoice==0?"Cuánto es doce más cuatro.":"Y si le sumas dos, cuánto es.");
            speaker.SetOutputToNull();
            return Convert.ToBase64String(data.ToArray());
        }
    }
    int CheckDictation(){
        testCall=true;
        ToggleVoice(true);
        if(audio==null)return 5;
        ToggleVoice(false);
        var frame=new DispatcherFrame();
        var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(125)};
        var watch=Stopwatch.StartNew();
        timer.Tick+=delegate{if(work==null || watch.Elapsed.TotalSeconds>35)frame.Continue=false;};
        Dictate();timer.Start();Dispatcher.PushFrame(frame);timer.Stop();
        CloseJob(work);CloseJob(health);audio.Dispose();
        return terminal && work==null && current.Context.Count==0 && input.Text.Contains("YouTube")?0:5;
    }
    string testDetail="";
    int testRequests=0;
    bool testGranted=false;
    int CheckCall(string file){
        testCall=true;
        var frame=new DispatcherFrame();
        var deadline=Stopwatch.StartNew();
        bool paused=false,resumed=false;
        int attempts=0;
        var watch=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(140)};
        watch.Tick+=delegate{
            if(!inCall || deadline.Elapsed.TotalSeconds>85){frame.Continue=false;return;}
            if(file!=null && completedVoice==0 && ++attempts==2)Snapshot(file);
            if(completedVoice>=2 && job=="listen" && work!=null && Txt("CallState").Text=="Escuchando"){
                if(!paused){
                    PauseCall();paused=muted && work==null;
                    if(paused)PauseCall();
                }else{
                    resumed=!muted;
                    EndCall("Prueba terminada.");frame.Continue=false;
                }
            }
        };
        BeginCall();watch.Start();Dispatcher.PushFrame(frame);watch.Stop();
        if(inCall)EndCall("Prueba terminada.");
        if(audio!=null)audio.Dispose();
        if(file!=null)File.WriteAllLines(Path.ChangeExtension(file,"log"),current.Lines.Select(line=>line.Item2));
        if(testingPermissions && !(testRequests==1 && !testGranted && current.Context.Count==4 &&
            current.Context[3]["content"].Contains("cancelada") && current.Pending=="" &&
            (testVoiceProject ? testDetail.Contains("Python") && testDetail.Contains("sumar") && testDetail.Contains("logica.py") && current.ProjectFolder==""
            : testDetail.Contains("camarones fritos con queso crema") && testDetail.Contains("YouTube"))))return 9;
        return !inCall && work==null && voice==null && playback==null && nextTurn==null && paused && resumed &&
            current.Context.Count==4 && completedVoice==2?0:4;
    }
}
