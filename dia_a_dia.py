"""Tela do dia a dia: hora, clima, próxima reunião e e-mails importantes."""
import http.client
import imaplib
import io
import json
import math
import os
import random
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from datetime import time as dtime
from pathlib import Path
from urllib.parse import quote, urljoin
from zoneinfo import ZoneInfo

from dateutil.rrule import rrulestr
from PIL import Image, ImageDraw, ImageFont

CUBE_URL = os.environ.get("CUBE_UPLOAD_URL", "")
BOUNDARY = "----CaretinhaCuboBoundary"
# Telas do cubo: a Photo mostra o GIF deste programa, e a Classic é o relógio dele, usado com o computador desligado.
TEMA_FOTO, TEMA_RELOGIO = 2, 0

# Padrão: Belém, Pará.
FUSO = os.environ.get("CUBE_TIMEZONE", "America/Belem")
LATITUDE = os.environ.get("CUBE_LATITUDE", "-1.4558")
LONGITUDE = os.environ.get("CUBE_LONGITUDE", "-48.4902")

TZ = ZoneInfo(FUSO)
CLIMA_URL = (
    f"https://api.open-meteo.com/v1/forecast?latitude={LATITUDE}&longitude={LONGITUDE}"
    "&current=temperature_2m&hourly=precipitation_probability&forecast_hours=26"
    f"&timezone={quote(FUSO, safe='')}"
)
# Um endereço iCal por linha. Cada um dá acesso de leitura à agenda: fica fora do repositório e nunca vai para o log.
AGENDA_FILE = Path(
    os.environ.get("AGENDA_ICAL_FILE", "~/.config/cubo-monitor/agenda_ical.txt")
).expanduser()
# Primeira linha: endereço do Gmail. Segunda: senha de app. Também fora do repositório e do log.
EMAIL_FILE = Path(os.environ.get("EMAIL_FILE", "~/.config/cubo-monitor/gmail.txt")).expanduser()
EMAIL_BUSCA = "is:unread is:important newer_than:1d"

INTERVALO_CLIMA = 900
INTERVALO_EMAIL = 120
INTERVALO_FALHA_EMAIL = 300
INTERVALO_AGENDA = 300
INTERVALO_FALHA = 60
VALIDADE = 3600
NOVA_TENTATIVA_ENVIO = 25

AVISO_REUNIAO_MIN = 15
DURACAO_AGORA_MIN = 5

# A partir desta chance, a hora conta como chuva.
CHUVA_MINIMA = 50
PREVISAO_CHUVA = timedelta(hours=24)
# As gotas aparecem durante um minuto, de cinco em cinco, quando a chuva está a até 12 horas.
ANIMACAO_CHUVA = timedelta(hours=12)
CHUVA_A_CADA_MIN = 5

SONO_INICIO, SONO_FIM = dtime(22, 30), dtime(6, 0)

VERDE, AZUL = (20, 215, 135), (65, 195, 255)
AMBAR, CIANO = (250, 180, 25), (60, 210, 255)
VERMELHO = (240, 55, 75)
TEXTO = (225, 235, 250)
NUVEM, GOTA = (185, 200, 220), (65, 165, 255)

SEM_CLIMA = "Clima sem dados"
DIAS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")


class Fonte:
    """Guarda o último dado bom e só consulta a origem de tempos em tempos."""

    def __init__(self, nome, buscar, intervalo, intervalo_falha=INTERVALO_FALHA):
        self.nome, self.buscar = nome, buscar
        self.intervalo, self.intervalo_falha = intervalo, intervalo_falha
        self.valor = None
        self.obtido_em = self.proxima = float("-inf")

    def ler(self):
        agora = time.monotonic()
        if agora >= self.proxima:
            try:
                self.valor = self.buscar()
                self.obtido_em = agora
                self.proxima = agora + self.intervalo
            except Exception as e:
                # Só o tipo do erro: a mensagem poderia conter endereço ou senha.
                print(f"FALHA em {self.nome}: {type(e).__name__}", flush=True)
                self.proxima = agora + self.intervalo_falha
        return self.valor if agora - self.obtido_em <= VALIDADE else None


def baixar(url: str) -> str:
    with urllib.request.urlopen(url, timeout=15) as resp:
        return resp.read().decode("utf-8")


def buscar_clima() -> dict:
    dados = json.loads(baixar(CLIMA_URL))
    horas = dados["hourly"]
    chances = [
        (datetime.fromisoformat(h).replace(tzinfo=TZ), p)
        for h, p in zip(horas["time"], horas["precipitation_probability"])
        if p is not None
    ]
    return {"temp": round(dados["current"]["temperature_2m"]), "chances": chances}


def proxima_chuva(clima: dict | None, agora: datetime) -> tuple[datetime, int] | None:
    """Primeira hora de chuva nas próximas 24 horas; sem nenhuma, a de maior chance."""
    if not clima:
        return None
    # A hora que já começou fica de fora: o Open-Meteo informa a chance da hora anterior ao horário.
    futuras = [(h, p) for h, p in clima["chances"] if agora < h <= agora + PREVISAO_CHUVA]
    chuvosas = [(h, p) for h, p in futuras if p >= CHUVA_MINIMA]
    return chuvosas[0] if chuvosas else max(futuras, key=lambda x: x[1], default=None)


def texto_chuva(chuva: tuple[datetime, int] | None, agora: datetime) -> str:
    if not chuva:
        return SEM_CLIMA
    hora, chance = chuva
    dia = "" if hora.date() == agora.date() else f"{DIAS[hora.weekday()]} "
    return f"{chance}% / {dia}{hora.hour}h"


def buscar_agendas() -> list[str]:
    """Baixa todas as agendas do arquivo, uma por linha."""
    enderecos = AGENDA_FILE.read_text(encoding="utf-8").split()
    if not enderecos:
        raise ValueError("arquivo de agendas vazio")
    textos = [baixar(e) for e in enderecos]
    if any("BEGIN:VCALENDAR" not in texto for texto in textos):
        raise ValueError("resposta não é iCal")
    return textos


def buscar_emails() -> int:
    """Conta as mensagens da caixa de entrada, sem abrir nem marcar nenhuma como lida."""
    usuario, senha = EMAIL_FILE.read_text(encoding="utf-8").strip().split("\n", 1)
    # Sem este contexto, o imaplib não confere o certificado, e a senha poderia ir para um impostor.
    contexto = ssl.create_default_context()
    with imaplib.IMAP4_SSL("imap.gmail.com", timeout=15, ssl_context=contexto) as gmail:
        gmail.login(usuario.strip(), "".join(senha.split()))
        situacao, _ = gmail.select("INBOX", readonly=True)
        if situacao != "OK":
            raise ValueError("caixa de entrada indisponível")
        situacao, dados = gmail.search(None, "X-GM-RAW", f'"{EMAIL_BUSCA}"')
        if situacao != "OK":
            raise ValueError("busca recusada")
        return len((dados[0] or b"").split())


def texto_emails(quantos: int | None) -> str:
    if quantos is None:
        return "E-mail sem dados"
    if quantos == 0:
        return "Sem e-mail importante"
    if quantos > 99:
        return "99+ importantes"
    return f"{quantos} e-mail importante" if quantos == 1 else f"{quantos} e-mails importantes"


def ler_data(params: str, valor: str) -> datetime | date:
    if "T" not in valor:
        return datetime.strptime(valor, "%Y%m%d").date()
    if valor.endswith("Z"):
        return datetime.strptime(valor, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    achado = re.search(r'TZID="?([^";:]+)', params)
    try:
        fuso = ZoneInfo(achado.group(1)) if achado else TZ
    except Exception:
        fuso = TZ
    return datetime.strptime(valor, "%Y%m%dT%H%M%S").replace(tzinfo=fuso)


_defeitos_avisados = set()


def avisar_defeito(erro: Exception) -> None:
    """Registra uma vez por tipo, sem o conteúdo do evento."""
    tipo = type(erro).__name__
    if tipo not in _defeitos_avisados:
        _defeitos_avisados.add(tipo)
        print(f"Evento com defeito ignorado na agenda: {tipo}", flush=True)


def ler_eventos(ics: str) -> list[dict]:
    """Eventos com hora marcada; os de dia inteiro ficam de fora."""
    linhas = re.sub(r"\r?\n[ \t]", "", ics).splitlines()
    eventos, ev, aninhado = [], None, 0
    for linha in linhas:
        if linha == "BEGIN:VEVENT":
            ev, aninhado = {"exdates": set()}, 0
        elif ev is None:
            continue
        elif linha == "END:VEVENT":
            if isinstance(ev.get("inicio"), datetime) and not ev.get("defeito"):
                eventos.append(ev)
            ev = None
        elif linha.startswith("BEGIN:"):
            aninhado += 1
        elif linha.startswith("END:"):
            aninhado -= 1
        elif aninhado == 0:
            achado = re.match(r'([A-Z-]+)((?:;[^=]+=(?:"[^"]*"|[^;:]*))*):(.*)', linha)
            if not achado:
                continue
            nome, params, valor = achado.groups()
            try:
                if nome == "DTSTART":
                    ev["inicio"] = ler_data(params, valor)
                elif nome == "RRULE":
                    ev["rrule"] = valor
                elif nome == "EXDATE":
                    ev["exdates"].update(ler_data(params, v) for v in valor.split(","))
                elif nome == "RECURRENCE-ID":
                    ev["substitui"] = ler_data(params, valor)
                elif nome == "UID":
                    ev["uid"] = valor
                elif nome == "STATUS":
                    ev["cancelado"] = valor == "CANCELLED"
            except ValueError as e:
                ev["defeito"] = True
                avisar_defeito(e)
    return eventos


def ocorrencias(ev: dict, de: datetime, ate: datetime) -> list[datetime]:
    if "rrule" not in ev:
        return [ev["inicio"]] if de <= ev["inicio"] <= ate else []
    # Repetições dentro do mesmo dia ou com intervalo zero poderiam travar o programa.
    if re.search(r"FREQ=(SECONDLY|MINUTELY|HOURLY)|BY(HOUR|MINUTE|SECOND)=|INTERVAL=0*(;|$)", ev["rrule"]):
        raise ValueError("repetição não aceita")
    # O dateutil exige UNTIL em UTC quando o início tem fuso.
    regra = re.sub(r"UNTIL=(\d{8})(?=;|$)", r"UNTIL=\1T235959Z", ev["rrule"])
    regra = re.sub(r"UNTIL=(\d{8}T\d{6})(?=;|$)", r"UNTIL=\1Z", regra)
    return rrulestr(regra, dtstart=ev["inicio"]).between(de, ate, inc=True)


def proxima_reuniao(ics: str, agora: datetime) -> datetime | None:
    """Próximo início ainda hoje, contando o que começou há poucos minutos."""
    de = agora - timedelta(minutes=DURACAO_AGORA_MIN)
    ate = agora.replace(hour=23, minute=59, second=59)
    eventos = ler_eventos(ics)
    # Ocorrência remarcada ou cancelada: a data original sai da série.
    trocadas = {(e.get("uid"), e["substitui"]) for e in eventos if "substitui" in e}
    inicios = []
    for ev in eventos:
        if ev.get("cancelado"):
            continue
        try:
            datas = ocorrencias(ev, de, ate)
        except Exception as e:
            avisar_defeito(e)
            continue
        for inicio in datas:
            if inicio in ev["exdates"]:
                continue
            if "substitui" not in ev and (ev.get("uid"), inicio) in trocadas:
                continue
            inicios.append(inicio)
    return min(inicios).astimezone(TZ) if inicios else None


def texto_reuniao(agendas: list[str] | None, agora: datetime) -> tuple[str, bool]:
    """Devolve a linha da agenda e se a reunião está próxima."""
    if not AGENDA_FILE.exists():
        return "Agenda a ligar", False
    if agendas is None:
        return "Agenda sem dados", False
    inicios = [i for ics in agendas if (i := proxima_reuniao(ics, agora))]
    if not inicios:
        return "Sem mais reuniões", False
    inicio = min(inicios)
    minuto = agora.replace(second=0, microsecond=0)
    faltam = int((inicio - minuto).total_seconds() // 60)
    if faltam <= 0:
        return "Reunião agora", True
    if faltam < 60:
        return f"Reunião em {faltam} min", faltam <= AVISO_REUNIAO_MIN
    return f"Reunião às {inicio:%H:%M}", False


def load_font(size: int):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def hora_de_dormir(agora: datetime) -> bool:
    return agora.time() >= SONO_INICIO or agora.time() < SONO_FIM


def minuto_de_chuva(chuva: tuple[datetime, int] | None, agora: datetime) -> bool:
    if not chuva or agora.minute % CHUVA_A_CADA_MIN:
        return False
    hora, chance = chuva
    return chance >= CHUVA_MINIMA and hora <= agora + ANIMACAO_CHUVA


RAIO_OLHO = 43
QUADROS = 16


def mascara_olho(angulo: float, piscando: bool) -> Image.Image:
    """Aro com pupila apoiada na borda; ângulo 0 é embaixo. Desenhado em 4x para suavizar."""
    k, r = 4, RAIO_OLHO
    c = r * k
    m = Image.new("L", (2 * c, 2 * c), 0)
    d = ImageDraw.Draw(m)
    if piscando:
        d.rounded_rectangle((2 * k, c - 4 * k, 2 * c - 2 * k, c + 4 * k), 4 * k, fill=255)
    else:
        d.ellipse((0, 0, 2 * c - 1, 2 * c - 1), outline=255, width=8 * k)
        px = c + 0.435 * c * math.sin(angulo)
        py = c + 0.435 * c * math.cos(angulo)
        rp = 0.456 * c
        d.ellipse((px - rp, py - rp, px + rp, py + rp), fill=255)
    return m.resize((2 * r, 2 * r), Image.LANCZOS)


def balanco_pupila(agitado: bool = False) -> list[float]:
    """Ângulos de um vaivém que começa e termina embaixo, diferente a cada imagem."""
    amplo = random.choice((-1, 1)) * (random.uniform(75, 95) if agitado else random.uniform(40, 60))
    leve = random.uniform(-25, 25) if agitado else random.uniform(-15, 15)
    voltas = 2 if agitado else 1
    fases = (2 * math.pi * voltas * i / QUADROS for i in range(QUADROS))
    return [math.radians(amplo * math.sin(f) + leve * math.sin(2 * f)) for f in fases]


# Quanto a pálpebra cobre o olho em cada quadro: pesa, fecha, dorme um pouco e reabre.
PALPEBRAS = (0.45, 0.48, 0.52, 0.57, 0.63, 0.7, 0.78, 0.88, 1, 1, 1, 1, 1, 0.85, 0.65, 0.5)


def desenhar_palpebra(img: Image.Image, x: int, y: int, cor: tuple, fechada: float) -> None:
    """Cobre o miolo do olho de cima para baixo com um tom mais escuro da mesma cor."""
    k, r = 4, RAIO_OLHO - 7
    m = Image.new("L", (2 * r * k, 2 * r * k), 0)
    d = ImageDraw.Draw(m)
    d.ellipse((0, 0, 2 * r * k - 1, 2 * r * k - 1), fill=255)
    if fechada < 1:
        d.rectangle((0, 2 * r * k * fechada, 2 * r * k, 2 * r * k), fill=0)
    img.paste(tuple(c * 55 // 100 for c in cor), (x - r, y - r), m.resize((2 * r, 2 * r), Image.LANCZOS))


def sortear_gotas() -> list[tuple[int, int, int]]:
    """Posição inicial e velocidade; em 16 quadros cada gota volta ao ponto de partida."""
    return [(x + random.randint(0, 5), random.randrange(256), random.choice((1, 1, 2))) for x in range(2, 240, 7)]


def desenhar_chuva(d: ImageDraw.ImageDraw, gotas: list[tuple[int, int, int]], quadro: int) -> None:
    for x, y, veloz in gotas:
        y = (y + 16 * veloz * quadro) % 256 - 16
        d.line((x, y, x - 2, y + 7 + 4 * veloz), fill=(45, 105, 175) if veloz == 1 else (80, 160, 235), width=2)


def icone_chuva(quadro: int) -> Image.Image:
    """Nuvem com três gotas caindo, em um ciclo de 8 quadros. Desenhada em 4x para suavizar."""
    k = 4
    m = Image.new("RGB", (28 * k, 28 * k), (0, 0, 0))
    d = ImageDraw.Draw(m)
    for x, atraso in ((8, 0), (15, 5), (22, 2)):
        y = 13 + (quadro + atraso) % 8 * 1.5
        d.line((x * k, y * k, (x - 1.5) * k, (y + 4.5) * k), fill=GOTA, width=10)
    for x0, y0, x1, y1 in ((1, 7, 12, 17), (6, 1, 19, 15), (15, 5, 27, 17)):
        d.ellipse((x0 * k, y0 * k, x1 * k, y1 * k), fill=NUVEM)
    d.rectangle((6 * k, 10 * k, 21 * k, 17 * k), fill=NUVEM)
    return m.resize((28, 28), Image.LANCZOS)


def montar_gif(
    hora: str,
    temp: str,
    chuva: str,
    reuniao: str,
    perto: bool,
    emails: str | None = None,
    chovendo: bool = False,
    sono: bool = False,
) -> bytes:
    esq, dir_ = (AMBAR, CIANO) if perto else (VERDE, AZUL)
    # Reunião próxima vale mais que o sono, e o sono mais que a chuva.
    agitado = chovendo and not perto and not sono
    if sono:
        esq = VERMELHO
    elif agitado:
        esq = AZUL
    # Sem o e-mail ligado, as duas linhas ficam mais folgadas.
    y_olhos, y_reuniao, y_chuva = (93, 144, 178) if emails else (104, 166, 202)
    f_hora, f_temp, f_reuniao, f_chuva = (load_font(n) for n in (36, 30, 20, 18))
    x_chuva = 8 if chuva == SEM_CLIMA else 40

    quadros, duracoes = [], []
    piscada = None if sono else random.randrange(2, QUADROS - 2)
    gotas = sortear_gotas() if chovendo else []
    for i, angulo in enumerate([0.0] * QUADROS if sono else balanco_pupila(agitado)):
        img = Image.new("RGB", (240, 240), (0, 0, 0))
        d = ImageDraw.Draw(img)
        desenhar_chuva(d, gotas, i)
        d.text((8, 4), hora, fill=TEXTO, font=f_hora)
        d.text((232, 8), temp, fill=dir_, font=f_temp, anchor="ra")
        olho = mascara_olho(angulo, i == piscada)
        tremor_x, tremor_y = (random.randint(-2, 2), random.randint(-2, 2)) if agitado else (0, 0)
        for x_olho in (71 + tremor_x, 169 + tremor_x):
            y = y_olhos + tremor_y
            if i != piscada:
                r = RAIO_OLHO - 4
                d.ellipse((x_olho - r, y - r, x_olho + r, y + r), fill=(255, 255, 255))
            img.paste(esq, (x_olho - RAIO_OLHO, y - RAIO_OLHO), olho)
            if sono:
                desenhar_palpebra(img, x_olho, y, esq, PALPEBRAS[i])
        d.text((8, y_reuniao), reuniao, fill=esq, font=f_reuniao)
        if chuva != SEM_CLIMA:
            img.paste(icone_chuva(i), (7, y_chuva - 4))
        d.text((x_chuva, y_chuva + 17), chuva, fill=TEXTO, font=f_chuva, anchor="ls")
        if emails:
            d.text((8, 210), emails, fill=dir_, font=load_font(17))
        quadros.append(img)
        duracoes.append(260 if sono else 90 if agitado else 110 if i == piscada else 160)

    saida = io.BytesIO()
    quadros[0].save(
        saida, format="GIF", save_all=True, append_images=quadros[1:], duration=duracoes, loop=0
    )
    return saida.getvalue()


def push_gif(gif_bytes: bytes) -> None:
    body = (
        f"--{BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="agente_live.gif"\r\n'
        f"Content-Type: image/gif\r\n\r\n"
    ).encode() + gif_bytes + f"\r\n--{BOUNDARY}--\r\n".encode()
    req = urllib.request.Request(
        CUBE_URL,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={BOUNDARY}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        resp.read()


def mostrar_tela() -> None:
    """Devolve a tela do dia a dia, que o vigia do Windows troca pelo relógio do cubo ao desligar."""
    try:
        for tema, estado in ((TEMA_FOTO, 1), (TEMA_RELOGIO, 0)):
            url = urljoin(CUBE_URL, f"/theme/toggle?id={tema}&state={estado}")
            with urllib.request.urlopen(url, timeout=5) as resp:
                resp.read()
    except urllib.error.HTTPError:
        pass  # Este cubo não troca de tema por este endereço, e o envio das imagens não depende disso.


def main() -> None:
    if not CUBE_URL:
        sys.exit("Set CUBE_UPLOAD_URL, for example http://192.168.1.50/photo/upload")
    uma_vez = "--uma-vez" in sys.argv[1:]
    clima = Fonte("clima", buscar_clima, INTERVALO_CLIMA)
    agenda = Fonte("agenda", buscar_agendas, INTERVALO_AGENDA)
    email = Fonte("e-mail", buscar_emails, INTERVALO_EMAIL, INTERVALO_FALHA_EMAIL)
    enviado, tentar_em, na_tela = None, 0.0, False

    while True:
        dados_clima = clima.ler()
        agendas = agenda.ler() if AGENDA_FILE.exists() else None
        emails = texto_emails(email.ler()) if EMAIL_FILE.exists() else None
        agora = datetime.now(TZ)
        reuniao, perto = texto_reuniao(agendas, agora)
        # Uma reunião próxima vale mais do que a hora de dormir.
        sono = hora_de_dormir(agora) and not perto
        if sono:
            reuniao = "Hora de dormir."
        prevista = proxima_chuva(dados_clima, agora)
        chovendo = minuto_de_chuva(prevista, agora)
        temp = f"{dados_clima['temp']}°" if dados_clima else "--°"
        chuva = texto_chuva(prevista, agora)
        tela = (f"{agora:%H:%M}", temp, chuva, reuniao, perto, emails, chovendo, sono)

        # A hora faz parte da tela, então há um envio por minuto.
        if tela != enviado and time.monotonic() >= tentar_em:
            try:
                push_gif(montar_gif(*tela))
                if not na_tela:
                    mostrar_tela()
                    na_tela = True
                enviado, resultado = tela, "enviado"
            except (OSError, http.client.HTTPException) as e:
                tentar_em = time.monotonic() + NOVA_TENTATIVA_ENVIO
                resultado = f"FALHA NO ENVIO: {e}"
            print(f"[{agora:%H:%M:%S}] {reuniao} | {temp} | {chuva} | {emails}{' | gotas' if chovendo else ''} | {resultado}", flush=True)

        if uma_vez:
            sys.exit(0 if enviado == tela else 1)
        time.sleep(2)


if __name__ == "__main__":
    main()
