🇧🇷 Português · [🇺🇸 English](README.en.md)

# Pomar Notas

O Notas do macOS: pastas, checklists, tabelas, imagens e Nota Rápida, tudo guardado no próprio computador.

Faz parte do **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, que dá o jeito do Mac a qualquer computador com Ubuntu 24.04, principalmente aos Macs antigos. O desenvolvimento acontece no `pomar-os`; este repositório é uma cópia sincronizada a cada versão, para quem quer estudar ou reaproveitar só este programa.

![Notas](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/notas.webp)

## O que faz

- Pastas, lista com miniaturas e editor; visualizar como Lista (⌘1) ou Galeria (⌘2)
- Estilos Título, Cabeçalho, Subcabeçalho, Corpo e Monoespaçado; listas com marcadores, tracejada e numerada
- Checklists (⇧⌘L) com "Mover Itens Marcados para o Fim", tabelas (⌥⌘T), imagens, links e as cores de destaque do Sequoia
- Fixar notas, ordenar por data ou título e buscar na nota (⌘F) ou em todas (⌥⌘F)
- Exportar como PDF, texto ou Markdown; importar .txt, .md e .html; imprimir
- Apagadas Recentemente por 30 dias e a Nota Rápida, uma janelinha que fica na frente

## Atalhos

| Atalho | O que faz |
|---|---|
| ⌘N | nova nota |
| ⇧⌘N | nova pasta |
| ⇧⌘T / ⇧⌘H / ⇧⌘J / ⇧⌘B | título / cabeçalho / subcabeçalho / corpo |
| ⇧⌘M | monoespaçado |
| ⇧⌘7 / ⇧⌘8 / ⇧⌘9 | listas |
| ⇧⌘L / ⇧⌘U | checklist / marcar item |
| ⌥⌘T | tabela |
| ⌘K | link |
| ⌘F / ⌥⌘F | buscar na nota / em todas |
| ⌘1 / ⌘2 | lista / galeria |
| ⌘P | imprimir |

## Usar

O jeito mais simples é instalar o Pomar OS inteiro: veja o [guia de instalação](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALAR.md).

Para estudar ou rodar só este programa num Ubuntu 24.04 com KDE Plasma 5, o código está em `src/` (com `src/comum/`, a biblioteca comum dos apps). As dependências de cada app estão na etapa `75-macos.sh` do pomar-os.

Os nomes que aparecem na tela vêm do pacote de marca (`src/comum/marca.py`).

## Testes

Os arquivos `teste_*.py` rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com dados e serviços falsos.

## Licença e autores

GPL-3.0. Criado por **Alan Grossi** e **Claude** (Anthropic), 2026.

