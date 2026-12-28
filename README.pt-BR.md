<div align="center">

<img src="docs/icone.png" width="96" alt="Ícone do MeshDeck">

# MeshDeck

**Visualizador e biblioteca de modelos 3D para Windows, feito para quem imprime em 3D.**
Abra, meça, posicione e redimensione seus modelos, e navegue pelas suas pastas com miniaturas.
Uma alternativa gratuita ao 3D Viewer do Windows, que foi descontinuado.

<sub>Antigo <i>Visualizador STL</i>.</sub>

[![Ko-fi](https://img.shields.io/badge/Apoie_no-Ko--fi-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/darkdragonal)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-00ae9b)

🇺🇸 [English](README.md) &nbsp;|&nbsp; 🇧🇷 **Português**

</div>

![Visualizador](docs/pt/visualizador.png)

## Recursos

- **Formatos:** STL (texto e binário), 3MF (inclusive projetos do OrcaSlicer, Bambu Studio e PrusaSlicer), OBJ e PLY. Arquivos **.zip** do Printables e do Thingiverse abrem direto, com a escolha dos modelos de dentro.
- **Ferramentas na própria peça:** mover, rotacionar (livre ou de 5 em 5°) e escalar arrastando os controles na própria peça.
- **Medir distância** entre dois pontos do modelo, com ΔX, ΔY e ΔZ.
- **Vários objetos na mesa:** importe mais modelos, selecione com um clique e use **Organizar automaticamente** para distribuí-los sem encostar.
- **Desfazer e refazer** (Ctrl+Z / Ctrl+Y) em todas as alterações.
- **Volume de impressão configurável:** o objeto fica vermelho quando sai da área da mesa.
- **Biblioteca no estilo do Explorer do Windows 11:** voltar, avançar e pasta de cima no topo (Alt+← / Alt+→ e os botões laterais do mouse), **Recentes**, **Favoritos**, **Suas pastas** (cada pasta adicionada com nome, lugar e quantidade de modelos), ordenar por nome, data, tamanho ou tipo, painel de **Detalhes** que abre, fecha e muda de largura (Alt+Shift+P); as pastas mostram uma colagem dos modelos de dentro, alterne entre **Miniaturas** e **Lista**, ajuste o tamanho das miniaturas nas Configurações ou com Ctrl + roda do mouse, busque por nome e veja os detalhes (dimensões, triângulos, tamanho e data).
- **Organize seus arquivos sem sair do programa:** copiar, recortar, colar, renomear (F2), duplicar, criar pasta, extrair .zip e excluir (vai para a Lixeira). Tudo pode ser desfeito com **Ctrl+Z**, e nomes repetidos perguntam se é para substituir, pular ou manter os dois.
- **Até 4 janelas lado a lado**, cada uma com suas abas: arraste arquivos de uma para outra para mover (com Ctrl, copia) ou traga arquivos direto do Explorer do Windows.
- **Salvar a mesa** (Ctrl+S): guarda todas as peças no lugar num arquivo `.meshdeck`, para continuar depois.
- **Leve com modelos pesados:** os arquivos abrem em segundo plano, com barra de progresso e Cancelar; as miniaturas também.
- **Visual:** sombra na mesa, superfícies lisas, contorno na peça selecionada, câmera animada, giro automático e tema claro ou escuro (segue o Windows).
- **Prévia girando** do modelo selecionado na Biblioteca, e arrastar arquivos e pastas entre pastas, árvore, Favoritos e abas.
- **Separar e juntar peças:** um arquivo com várias partes soltas vira peças separadas (no 3MF, com os nomes do arquivo), que dá para mover sozinhas; **Ctrl + clique** seleciona várias para mover, girar ou juntar; **Face na mesa** (L) deita a face clicada na mesa.
- **Exportar em STL, 3MF, OBJ ou PLY** (tudo num arquivo ou cada peça num arquivo) e **tirar print da mesa (PNG)** pelo botão direito.
- **Painel lateral com 5 abas:** Objeto, Peças na mesa (esconder, duplicar, ocupação da mesa), Biblioteca rápida (arraste para a mesa), Aparência (cores, nome e tamanho da mesa) e Configurações. A largura é ajustável e um botão esconde o painel.
- **Três jeitos de trocar entre Biblioteca e Visualizador:** chave, trilho lateral ou botão único, à sua escolha, e **Ctrl+Tab** em todos.
- **Para quem imprime em 3D: abrir no fatiador.** Escolha o seu fatiador em **Configurações → Fatiador** (OrcaSlicer, PrusaSlicer, Bambu Studio, UltiMaker Cura, SuperSlicer, Creality Print, CHITUBOX, Lychee Slicer ou outro). Aí o botão direito num modelo da biblioteca ou na mesa ganha **Abrir no fatiador**. Da mesa, os objetos vão já na posição em que estão. Quem só quer ver os modelos pode ignorar essa opção.
- **7 idiomas:** Português, English, Español, Français, Deutsch, Italiano e 日本語. O programa abre no idioma do Windows e pode ser trocado em **Configurações → Idioma**.

<p align="center">
  <img src="docs/pt/biblioteca.png" width="49%" alt="Tela Biblioteca">
  <img src="docs/pt/ferramentas.png" width="49%" alt="Ferramentas e menu do botão direito">
</p>

## Como usar

| Ação | Como fazer |
|---|---|
| Mover uma peça | Arrastar a peça com o botão esquerdo |
| Girar a mesa | Arrastar com o botão direito (ou com o esquerdo fora das peças) |
| Deslocar a vista | Arrastar com o botão do meio ou com **Shift** |
| Selecionar várias peças | **Ctrl** + clique · **Ctrl+A** todas |
| Separar em partes / juntar peças | **Ctrl+Shift+S** / **Ctrl+J** |
| Deitar uma face na mesa | **L** e clique na face |
| Zoom | Roda do mouse |
| Menu de ferramentas | Clique com o botão direito (sem arrastar) |
| Mover / Rotacionar / Escalar / Medir | **M** / **R** / **S** / **D** (Esc para sair) |
| Rotação livre, sem travar de 5 em 5° | Segurar **Shift** enquanto arrasta o anel |
| Ajustar à tela | **F** ou duplo clique |
| Abrir / Adicionar à mesa / Exportar | **Ctrl+O** / **Ctrl+I** / **Ctrl+E** |
| Desfazer / Refazer | **Ctrl+Z** / **Ctrl+Y** |
| Remover objeto | **Delete** |

Todos os atalhos, inclusive os da biblioteca, ficam em **Configurações → Atalhos do teclado** (ou **F1**). As ferramentas mais usadas também ficam na barra no canto superior esquerdo da mesa.

**Atualizações:** a versão do GitHub avisa no rodapé da janela quando sai versão nova (consulta o GitHub no máximo uma vez por dia; dá pra desligar em **Configurações → Sistema**). A versão da Microsoft Store é atualizada pela própria loja.

## Instalação

### Opção 1: baixar o programa pronto
1. Na página de [Releases](../../releases/latest), baixe o arquivo **`MeshDeck-…-windows.zip`**.
2. Extraia numa pasta (por exemplo, `Documentos\MeshDeck`) e abra o **MeshDeck.exe**.

> **“O Windows protegeu o computador”?** Isso aparece porque o programa não tem assinatura digital paga. Clique em **Mais informações → Executar assim mesmo**. O código é aberto e o `.exe` é montado automaticamente pelo próprio GitHub a partir dele (veja a aba *Actions*).

### Opção 2: rodar a partir do código
1. Instale o [Python 3.10 ou mais novo](https://www.python.org/downloads/) marcando a opção **Add python.exe to PATH**.
2. Baixe este repositório (botão **Code → Download ZIP**) e extraia.
3. Dê dois cliques em **`Testar_sem_EXE.bat`** para abrir o programa direto.
4. Para gerar o `.exe`, dê dois cliques em **`Gerar_EXE.bat`**. O programa fica na pasta `dist\MeshDeck`.

Se preferir o terminal:

```bat
pip install -r requirements.txt
python MeshDeck.py
```

### Abrir arquivos com dois cliques
No programa (versão `.exe`), vá em **Configurações → Sistema → Usar como visualizador padrão** e siga as instruções. Isso vale para `.stl`, `.3mf`, `.obj` e `.ply`.

## Perguntas frequentes

**Onde ficam as configurações e as miniaturas?**
Na pasta `Dados`, ao lado do programa: vão junto no OneDrive ou no pendrive e continuam lá depois de formatar o PC. Uma cópia fica no PC, então dá para baixar uma versão nova em qualquer pasta sem perder nada. As miniaturas e o registro de erros ficam em `%APPDATA%\VisualizadorSTL`. Se algo der errado, o arquivo `erros.log` dessa pasta ajuda a descobrir o motivo. As miniaturas podem ser apagadas em **Biblioteca → Limpar cache de miniaturas**.

**O modelo aparece vermelho.**
Ele está fora do volume de impressão. Ajuste o tamanho da sua impressora em **Aparência → Mesa da impressora** (o padrão é 220 × 220 × 250 mm).

## Traduções

Todos os textos ficam no arquivo [`idiomas.py`](idiomas.py). Encontrou uma tradução estranha ou quer adicionar um idioma? Abra uma *issue* ou envie um *pull request* — é só seguir o modelo dos idiomas que já estão lá.

## Apoie o projeto

Se o MeshDeck te ajudou, considere me pagar um café ☕

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/darkdragonal)

Sugestões e problemas são bem-vindos na aba [Issues](../../issues).

## Licença

Distribuído sob a licença MIT. Veja o arquivo [LICENSE](LICENSE).

