# Shows the cube's own clock when Windows starts to shut down.
# dia_a_dia.py brings the normal screen back. Replace the address with your cube's IP.
Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @'
using System;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public class VigiaCubo : NativeWindow {
    const string Cubo = "http://192.168.1.50";
    const int Foto = 2, Relogio = 0;
    const int WM_QUERYENDSESSION = 0x11, WM_ENDSESSION = 0x16;
    readonly string log;

    [DllImport("kernel32.dll")]
    static extern bool SetProcessShutdownParameters(uint nivel, uint opcoes);

    public VigiaCubo(string arquivoLog) {
        log = arquivoLog;
        SetProcessShutdownParameters(0x3FF, 0); // notified before other programs
        CreateHandle(new CreateParams { Caption = "VigiaCubo" });
        Anotar("vigia iniciado");
    }

    void Anotar(string texto) {
        try { File.AppendAllText(log, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss ") + texto + "\r\n"); } catch { }
    }

    static void Alternar(int tema, int estado) {
        var r = (HttpWebRequest)WebRequest.Create(Cubo + "/theme/toggle?id=" + tema + "&state=" + estado);
        r.Proxy = null;
        r.Timeout = 2200;
        using (r.GetResponse()) { }
    }

    void Trocar(int entra, int sai, string nome) {
        try {
            Alternar(entra, 1);
            Alternar(sai, 0);
            Anotar(nome + ": ok");
        } catch (Exception e) { Anotar(nome + ": falhou, " + e.GetType().Name); }
    }

    protected override void WndProc(ref Message m) {
        if (m.Msg == WM_QUERYENDSESSION) {
            Trocar(Relogio, Foto, "relogio");
            m.Result = new IntPtr(1);
            return;
        }
        // Shutdown canceled: bring the normal screen back.
        if (m.Msg == WM_ENDSESSION && m.WParam == IntPtr.Zero) Trocar(Foto, Relogio, "tela do dia a dia");
        base.WndProc(ref m);
    }
}
'@
$vigia = New-Object VigiaCubo (Join-Path $PSScriptRoot 'cubo-relogio.log')
[System.Windows.Forms.Application]::Run()
