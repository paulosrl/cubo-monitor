[English](en.md) | **Português**

# Transformei um relógio de mesa de US$ 6 em um assistente pessoal 24 horas

*Um cubo com tela de 240×240, um programa em Python e um par de olhos que muda de cor conforme o meu dia.*

![Cubo amarelo sobre a mesa, com hora, 31°, dois olhos verdes de desenho animado e três linhas de texto na tela](../photos/1-normal-green.jpg)

*Em uma olhada: hora, temperatura, próxima reunião, chance de chuva e e-mails importantes.*

Comprei [este reloginho de clima no AliExpress](https://www.aliexpress.com/item/1005011924447121.html) e descobri que a galeria de fotos dele aceita GIFs animados. Foi a brecha de que eu precisava: se um programa consegue desenhar uma imagem, ele consegue controlar a tela. O firmware continua sendo o de fábrica.

Um assistente precisa de nome. A partir de agora, vamos chamá-lo de **Bento**, o meu assistente pessoal.

## A arquitetura

O projeto tem três partes: os serviços na internet, um PC e o Bento, que é o próprio cubo.

![Diagrama: Open-Meteo, Google Agenda e Gmail enviam dados ao PC, que monta um GIF e o envia por Wi-Fi ao Bento; o Bento responde com uma confirmação](images/arquitetura.png)

*O PC faz todo o trabalho. O Bento só exibe o resultado.*

- **Serviços na internet:** fornecem o clima, os compromissos e a contagem de e-mails.
- **PC:** roda um programa de cerca de 450 linhas, que consulta os serviços, decide o que mostrar e desenha a tela.
- **Bento:** tem um chip ESP8266 com Wi-Fi e um pequeno servidor web. Ele recebe a imagem e a coloca na tela.

Essa divisão tem uma vantagem: o chip é modesto, mas não precisa entender de agenda nem de e-mail.

## Como o Bento se comunica pelo Wi-Fi

Na configuração inicial, informei a ele o nome e a senha do Wi-Fi. Desde então, ele entra na rede sozinho e ganha um endereço IP, como qualquer celular ou impressora.

Nesse endereço, o Bento mantém uma página web de configurações. Quando alguém envia uma foto por ela, o navegador faz um pedido HTTP para `/photo/upload`. Meu programa faz exatamente o mesmo pedido, sem o navegador.

A conversa é direta, dentro da rede interna, e sempre começa pelo PC:

- O PC abre uma conexão com o IP do Bento.
- Envia o GIF em um formulário HTTP.
- O Bento grava o arquivo na memória e responde com o código 200, que significa "recebido".
- A galeria do Bento passa a exibir a nova imagem.

Com o caminho aberto, falta produzir a imagem. São cinco passos.

## Passo 1: buscar os dados

O programa fica em execução contínua e consulta cada fonte no seu próprio ritmo:

- **Clima, a cada 15 minutos:** o Open-Meteo devolve a temperatura e a chance de chuva para as coordenadas de Belém, onde moro. Não exige cadastro.
- **Agendas, a cada 5 minutos:** o Google Agenda oferece um link privado no formato iCal para cada agenda. O programa baixa as quatro que eu uso e procura o próximo compromisso do dia.
- **E-mails, a cada 2 minutos:** uma conexão IMAP, somente leitura, conta os importantes que chegaram nas últimas 24 horas e continuam não lidos. Nenhuma mensagem é aberta.

Se uma fonte falhar, a tela usa o último dado bom por até uma hora, enquanto o programa tenta de novo.

## Passo 2: escolher o estado

Com os dados em mãos, o programa define a cor dos olhos. A lista está em ordem de prioridade:

- **Amarelo:** faltam 15 minutos ou menos para uma reunião, ou ela acabou de começar.
- **Vermelho:** hora de dormir, das 22:30 às 6:00.
- **Azul:** a chance de chuva é de 50% ou mais. Aparece por um minuto, a cada cinco.
- **Verde:** nada urgente.

![O Bento com olhos amarelos e o texto Reunião em 10 min](../photos/2-meeting-amber.jpg)

*Percebo a cor antes mesmo de ler o texto.*

## Passo 3: desenhar os quadros

A biblioteca Pillow desenha a tela em camadas, sobre um fundo preto:

![Quatro quadros mostrando a montagem da tela: textos, aro e miolo dos olhos, pupila, cor e efeitos](images/montagem.png)

*Da tela só com textos ao quadro completo, com chuva.*

Chegar a esses olhos exigiu várias tentativas. Um rosto com sorriso ficou artificial, duas elipses pareciam apenas duas elipses, e a meia-lua ainda não convencia. Venceu o clássico dos desenhos animados: aro grosso, miolo branco e pupila grande.

Para dar vida, o aro fica parado e a pupila rola de um lado para o outro. O ângulo dela vem da soma de duas ondas:

```python
angulo = amplo * sin(fase) + leve * sin(2 * fase)
```

Os valores de `amplo` e `leve` são sorteados a cada imagem, então o movimento nunca é idêntico.

## Passo 4: montar o GIF

São 16 quadros, incluindo uma piscada. As ondas terminam onde começaram, e por isso a animação se repete sem tranco.

Cada estado também tem o seu ritmo. Na chuva, os olhos tremem e a pupila corre, enquanto gotas caem pela tela:

![O Bento com olhos azuis e gotas de chuva caindo pela tela](../photos/3-rain-blue.jpg)

*Previsão de chuva, na versão do Bento.*

À noite, tudo desacelera. As pálpebras pesam, fecham por um instante e voltam a abrir:

![O Bento às 22:30, com olhos vermelhos quase fechados e o texto Hora de dormir](../photos/4-bedtime-red.jpg)

*Difícil discutir com ele.*

## Passo 5: enviar ao Bento

O envio cabe em poucas linhas:

```python
req = urllib.request.Request(
    "http://<ip-do-bento>/photo/upload",
    data=body,
    headers={"Content-Type": f"multipart/form-data; boundary={BOUNDARY}"},
    method="POST",
)
```

O arquivo tem sempre o mesmo nome, então cada envio substitui o anterior e não enche a memória. Como a hora faz parte do desenho, sai um GIF novo por minuto, em geral com uns 50 KB. Se o Bento não responder, o programa espera 25 segundos e repete.

Depois disso, o ciclo recomeça sem a minha participação. O programa roda como um serviço: foi configurado para iniciar com o computador e voltar sozinho se travar.

## Segurança: o cuidado que não aparece na tela

O Bento é pequeno, mas vive na rede interna, ao lado do computador e do celular. E o programa que o alimenta usa credenciais importantes: quem tem o link privado de uma agenda lê todos os compromissos, e uma senha de app do Gmail abre a caixa de e-mail inteira.

Por isso, o projeto toma estes cuidados:

![Resumo dos seis cuidados de segurança: segredos fora do código, identidade conferida, acesso mínimo, log sem segredos, dados de fora filtrados e Bento sem credenciais das contas](images/seguranca.png)

*Seis cuidados que valem para qualquer projeto parecido.*

Uma revisão de segurança mostrou por que isso importa. A conexão com o Gmail era criptografada, mas não conferia se do outro lado estava mesmo o Google. Para testar, montamos um Gmail falso e usamos uma senha de mentira: a versão antiga a entregou, e a corrigida recusou a conexão. Depois disso, troquei a senha verdadeira.

Um cuidado fica por conta de quem usa: o aparelho aceita imagens sem pedir senha. O lugar dele é em uma rede confiável, sem acesso aberto pela internet.

A lição vale para qualquer dispositivo que entre na rede interna e dependa de senhas. Antes de ligá-lo, verifique o código e o que ele acessa. Um descuido em um aparelho simples pode comprometer o resto da infraestrutura.

## O que aprendi

**Um número que nunca muda não informa nada.** Meu primeiro contador somava todos os e-mails importantes não lidos. Eram mais de mil, e a tela mostraria "99+" para sempre. O limite de 24 horas reduziu a conta para 4.

**Agenda é mais difícil do que parece.** Há eventos que se repetem, datas puladas, remarcações e cancelamentos. Testei cada caso com eventos inventados antes de usar os meus.

**Todo atalho tem um limite.** As 24 horas do título dependiam de o PC ficar ligado: quando eu o desligava, a tela ficava parada na hora da última imagem. Na [versão 1.3](https://github.com/paulosrl/cubo-monitor/releases/tag/v1.3), o Windows avisa antes de desligar, e o Bento passa a mostrar o relógio que já vinha de fábrica. Quando o PC liga, os olhos voltam. Se ele dormir, travar ou ficar sem energia, a hora ainda para.

**Queda de energia também é teste.** Depois de uma, o Bento não entrou no Wi-Fi e parou na tela de configuração, provavelmente porque ligou antes de o roteador ficar pronto. Quando ele voltou à rede, o programa retomou os envios sozinho, sem nenhum ajuste.

![O Bento na tela Manual, com instruções em inglês e um QR code](../photos/5-setup-screen.jpg)

*Depois da queda de energia: a tela de configuração de fábrica.*

![O Bento com uma barra de progresso e o texto Connecting to WiFi](../photos/6-reconnecting.jpg)

*Voltando à rede. O endereço IP foi desfocado.*

## Faça o seu

O código está em [github.com/paulosrl/cubo-monitor](https://github.com/paulosrl/cubo-monitor), com as instruções de instalação. Este artigo descreve a [versão 1.0](https://github.com/paulosrl/cubo-monitor/releases/tag/v1.0), com uma atualização da 1.3.

Antes de comprar um aparelho parecido, confirme se ele tem uma galeria que aceita GIF, porque os vendedores podem mudar o modelo sem avisar. Se tiver, o resto é imaginação.

---

*Feito com a ajuda do Claude Code, da Anthropic, no código e no texto. Simulei algumas telas, porque nem sempre chove na hora da foto.*
