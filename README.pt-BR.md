# cubo-monitor

[English](README.md) | **Português**

Transforma um cubo barato do tipo "Smart Weather Clock" (ESP8266, tela de 240×240) em um assistente de mesa com olhos. O firmware continua o de fábrica: um programa em Python desenha um GIF animado e o envia por HTTP à galeria de fotos do cubo.

![O cubo sobre a mesa, com olhos verdes e a próxima reunião na tela](photos/1-normal-green.jpg)

A história do projeto: [leia o artigo](article/pt-BR.md).

## O que ele mostra

- Hora e temperatura atual
- Próxima reunião do dia, em quantas agendas você quiser
- Próxima chuva nas 24 horas seguintes: a primeira hora com 50% ou mais de chance ou, se não houver nenhuma, a de maior chance. Aparece como uma nuvem chovendo, com a chance e a hora, como "100% / 17h", e o dia da semana se for no dia seguinte ("dom 16h")
- E-mails importantes não lidos das últimas 24 horas (opcional)

Os olhos mudam conforme a situação:

| Olhos | Quando |
|---|---|
| Verdes | Normal |
| Amarelos | Uma reunião começa em até 15 minutos ou começou há no máximo 5 |
| Vermelhos e sonolentos | Hora de dormir, das 22:30 às 6:00 |
| Azuis e agitados, com chuva | Um minuto a cada cinco, quando a chance de chuva é de 50% ou mais nas próximas 12 horas |

Se houver mais de uma situação ao mesmo tempo, a reunião vem primeiro, depois o sono e por último a chuva.

| Reunião | Chuva | Hora de dormir |
|---|---|---|
| ![Olhos amarelos](photos/2-meeting-amber.jpg) | ![Olhos azuis e gotas de chuva](photos/3-rain-blue.jpg) | ![Olhos vermelhos e sonolentos](photos/4-bedtime-red.jpg) |

Os textos da tela e os comentários do código estão em português. Os textos ficam em `texto_reuniao()`, `texto_emails()`, `texto_chuva()`, `SEM_CLIMA`, `DIAS`, `montar_gif()` e `main()`.

## Funciona com o meu cubo?

Testei com [este aqui](https://www.aliexpress.com/item/1005011924447121.html). Os vendedores podem mudar o aparelho e o firmware sem avisar. Abra o endereço IP do seu cubo no navegador e vá até `/photo`: é preciso ter uma página "Photo Manager" que aceite GIFs de 240×240.

## Instalação

Você precisa de Linux ou WSL, Python 3.10 ou mais novo e a fonte DejaVu Sans ou Liberation Sans.

```bash
git clone https://github.com/paulosrl/cubo-monitor.git
cd cubo-monitor
pip install -r requirements.txt

export CUBE_UPLOAD_URL="http://192.168.1.50/photo/upload"   # o IP do seu cubo
python3 dia_a_dia.py --uma-vez                              # envia uma imagem e termina
python3 dia_a_dia.py                                        # fica em execução
```

Depois, prepare o cubo uma única vez:

1. Na página principal dele, selecione só o tema **Photo**.
2. Na página `/photo`, deixe marcado só o `agente_live.gif`.

### Configurações

| Variável | Padrão |
|---|---|
| `CUBE_UPLOAD_URL` | obrigatória |
| `CUBE_LATITUDE`, `CUBE_LONGITUDE` | Belém, Pará |
| `CUBE_TIMEZONE` | `America/Belem` |
| `AGENDA_ICAL_FILE` | `~/.config/cubo-monitor/agenda_ical.txt` |
| `EMAIL_FILE` | `~/.config/cubo-monitor/gmail.txt` |

### Agendas e e-mail

Os dois são arquivos de texto simples, guardados fora do repositório:

```bash
mkdir -p -m 700 ~/.config/cubo-monitor
touch ~/.config/cubo-monitor/agenda_ical.txt ~/.config/cubo-monitor/gmail.txt
chmod 600 ~/.config/cubo-monitor/*.txt
```

- **`agenda_ical.txt`**: um endereço iCal por linha. No Google Agenda, abra as Configurações, clique em uma agenda e copie o "Endereço secreto no formato iCal".
- **`gmail.txt`**: o seu endereço do Gmail na primeira linha e uma [senha de app](https://myaccount.google.com/apppasswords) na segunda. A senha de app exige a verificação em duas etapas na conta Google. Apague este arquivo se não quiser a linha de e-mails.

A linha de e-mails conta as mensagens da caixa de entrada que estão não lidas, marcadas como importantes pelo Gmail e com menos de 24 horas. Ela é atualizada a cada 2 minutos, e uma senha nova vale já na atualização seguinte.

### Segurança

**Trate os dois arquivos como senhas.** Com um endereço iCal, qualquer pessoa lê aquela agenda, e uma senha de app dá acesso à caixa de e-mail inteira.

O que o código faz:

- Confere o certificado do Gmail antes de enviar a senha.
- Abre a caixa de entrada só para leitura e apenas conta as mensagens.
- Quando uma busca falha, registra no log só o tipo do erro, sem a mensagem, que poderia conter um endereço ou uma senha.
- Ignora eventos de agenda com defeito, sem derrubar a tela.
- Envia ao cubo só a imagem pronta, sem a senha do e-mail nem os links das agendas.

Se um acesso vazar, cancele-o: apague a senha de app na sua conta Google ou redefina o endereço secreto nas configurações da agenda. Depois, atualize o arquivo.

Antes de ligar qualquer aparelho como este à sua rede interna, verifique o código e o que ele acessa.

### Iniciar sozinho

- **Linux ou WSL com systemd:** edite o [examples/cubo-dia-a-dia.service](examples/cubo-dia-a-dia.service), copie-o para `~/.config/systemd/user/` e rode:

  ```bash
  systemctl --user enable --now cubo-dia-a-dia
  loginctl enable-linger "$USER"
  ```

- **Windows com WSL:** edite também o [examples/cubo-wsl.vbs](examples/cubo-wsl.vbs) e coloque-o na pasta Inicializar (`Win+R`, depois `shell:startup`). Ele abre o WSL escondido e o mantém ligado.

### Mostrar o relógio do cubo ao desligar o Windows

Sem isto, a tela fica parada na hora da última imagem quando você desliga o PC. Um pequeno vigia escondido troca a tela para o relógio **Classic**, do próprio cubo, quando o Windows começa a desligar. O `dia_a_dia.py` devolve a tela normal depois do primeiro envio.

1. Ponha o endereço do seu cubo no [examples/cubo-relogio.ps1](examples/cubo-relogio.ps1) e copie o arquivo para `%LOCALAPPDATA%\cubo-monitor\`.
2. Copie o [examples/cubo-relogio.vbs](examples/cubo-relogio.vbs) para a pasta Inicializar (`Win+R`, depois `shell:startup`) e dê dois cliques nele para abrir o vigia agora.

Para usar outro relógio, troque o número do tema no `cubo-relogio.ps1` e no `dia_a_dia.py`: 0 é Classic, 3 é Dial, 4 é Simple e 6 é Flip Clock. O vigia grava o registro em `cubo-relogio.log`, ao lado do script.

## Se o cubo voltar à tela "Manual"

Depois de uma queda de energia, o cubo pode não conseguir entrar no Wi-Fi e mostrar a tela "Manual", com a rede "Smart weather clock". Isso pode acontecer quando ele liga antes de o roteador ficar pronto.

![O cubo na tela Manual, com instruções em inglês e um QR code](photos/5-setup-screen.jpg)

1. Espere o roteador voltar e reinicie o cubo pelo cabo USB.
2. Se a tela "Manual" aparecer de novo, conecte o celular à rede **Smart weather clock** e informe o seu Wi-Fi de 2,4 GHz na página que abrir. Se ela não abrir sozinha, tente `http://192.168.4.1`, o endereço padrão desse tipo de chip.

Se o endereço IP do cubo continuar o mesmo, o programa retoma os envios sozinho. Se mudar, ajuste `CUBE_UPLOAD_URL`. Para evitar a mudança, reserve um IP fixo para o cubo no roteador.

## Limitações

- O cubo só mostra o que o computador envia. Se o computador dormir, travar ou ficar sem energia, a tela para na última imagem. No desligamento normal do Windows, dá para [trocar para o relógio do próprio cubo](#mostrar-o-relógio-do-cubo-ao-desligar-o-windows).
- O meu cubo aceita envios sem pedir senha. Mantenha o seu em uma rede confiável e nunca o exponha à internet.
- Eventos de dia inteiro são ignorados, e todo evento com hora marcada conta como reunião.

## Créditos

Feito em conversa com o [Claude Code](https://claude.com/claude-code). Dados do clima: [Open-Meteo](https://open-meteo.com/).

## Licença

[MIT](LICENSE)
