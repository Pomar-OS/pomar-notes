# Integrar: Notas

Tudo está em `scripts/remote/arquivos/notas/`. Fora desta pasta nada foi alterado. "Notas" é o nome do próprio
macOS em português: vale para as duas marcas, sem chave nos pacotes de marca (proposta, se um dia precisar:
`notas=` e `palavras.notas=`, lidas com `marca.nome('notas', 'Notas')`). O app usa `marca.nome('computador')`
para o título "No Meu Mac" / "No Meu Computador" da barra lateral.

## 1. Instalação (75-macos.sh)

Depois de instalar os apps do macOS (antes do bloco "7) Aplica agora na sessão aberta"):

```bash
# Notas (estilo macOS); macbook-notas --nota-rapida abre a Nota Rápida
bash "$ARQ/notas/instalar.sh" "$DESKTOP_USER" || aviso "Notas não instalado"
```

No bloco `--remover`:

```bash
  bash "$ARQ/notas/instalar.sh" --remover || true
```

Sem pacote novo (`python3-pyqt5`, com QtPrintSupport, já está).

**Nota Rápida (canto ativo)**: o agente dos cantos ativos pode chamar `macbook-notas --nota-rapida` (no macOS o
canto inferior direito vem com Nota Rápida). Se já houver um Notas aberto, a janela abre no mesmo processo.

## 2. Dock e Colheita (não editei)

Ver `lembretes/INTEGRAR.md`, seção 3: na Dock padrão, `macbook-lembretes macbook-notas` logo depois de
`macbook-fotos`, como no macOS; na Colheita, `'macbook-notas.desktop'` em `PRIMEIRA` perto de Fotos.

## 3. Testes (85-testes.sh)

```bash
teste_app "Notas"                notas/teste_notas.py /usr/local/bin/macbook-notas
```

Capturas:

```bash
  app 47c-notas                  macbook-notas
  app 47d-nota-rapida            macbook-notas --nota-rapida
```

## 4. docs/DECISOES.md

| Data | Decisão | Motivo |
|---|---|---|
| 2026-12-24 | Notas próprio (`macbook-notas`, PyQt5, QTextEdit) no lugar de KNotes/outros | Três painéis, estilos, checklist, tabelas e galeria como no Sequoia; leve e com o nosso visual |
| 2026-12-24 | Armazenamento em SQLite (WAL, `synchronous=FULL`) em `~/.local/share/pomar/notas`, imagens em `anexos/` | Gravação automática atômica, busca rápida em centenas de notas, sem servidor |
| 2026-12-24 | Estado da checklist guardado ao lado do HTML (coluna `marcas`) | O HTML do Qt 5.15 não grava os marcadores de checklist; o Markdown sim, e a exportação .md sai com `- [x]` |
| 2026-12-24 | Sem trancar notas com senha | Criptografia mal feita é pior que nenhuma; fica para uma versão revisada |
| 2026-12-24 | Nota Rápida por `--nota-rapida`, retomando a última se editada há menos de 8 h | Como "Retomar a última Nota Rápida" do macOS (ligado por padrão) |

## 5. scripts/publicar/apps.py

```python
    dict(repo='pomar-notes', nome='Notas', en='Notes', pagina='notas',
         papel='Notas', papel_en='Notes',
         fontes=['notas'], bin='macbook-notas',
         imagens=['notas', 'notas-escuro', 'notas-galeria'],
         resumo='O Notas do macOS: pastas, checklists, tabelas, imagens e Nota Rápida, tudo guardado no próprio computador.',
         resumo_en='The macOS Notes app: folders, checklists, tables, images and Quick Note, all stored on your own computer.',
         itens=['Pastas, lista com miniaturas e editor; visualizar como Lista (⌘1) ou Galeria (⌘2)',
                'Estilos Título, Cabeçalho, Subcabeçalho, Corpo e Monoespaçado; listas com marcadores, tracejada e numerada',
                'Checklists (⇧⌘L) com "Mover Itens Marcados para o Fim", tabelas (⌥⌘T), imagens, links e as cores de destaque do Sequoia',
                'Fixar notas, ordenar por data ou título e buscar na nota (⌘F) ou em todas (⌥⌘F)',
                'Exportar como PDF, texto ou Markdown; importar .txt, .md e .html; imprimir',
                'Apagadas Recentemente por 30 dias e a Nota Rápida, uma janelinha que fica na frente'],
         itens_en=['Folders, a list with thumbnails and the editor; view as List (⌘1) or Gallery (⌘2)',
                   'Title, Heading, Subheading, Body and Monospaced styles; bulleted, dashed and numbered lists',
                   'Checklists (⇧⌘L) with "Move Checked Items to Bottom", tables (⌥⌘T), images, links and the Sequoia highlight colours',
                   'Pin notes, sort by date or title and search in the note (⌘F) or in all notes (⌥⌘F)',
                   'Export as PDF, text or Markdown; import .txt, .md and .html; print',
                   'Recently Deleted for 30 days and Quick Note, a small window that stays on top'],
         atalhos=[('⌘N', 'nova nota', 'new note'), ('⇧⌘N', 'nova pasta', 'new folder'),
                  ('⇧⌘T / ⇧⌘H / ⇧⌘J / ⇧⌘B', 'título / cabeçalho / subcabeçalho / corpo', 'title / heading / subheading / body'),
                  ('⇧⌘M', 'monoespaçado', 'monospaced'), ('⇧⌘7 / ⇧⌘8 / ⇧⌘9', 'listas', 'lists'),
                  ('⇧⌘L / ⇧⌘U', 'checklist / marcar item', 'checklist / check item'),
                  ('⌥⌘T', 'tabela', 'table'), ('⌘K', 'link', 'link'),
                  ('⌘F / ⌥⌘F', 'buscar na nota / em todas', 'find in note / in all notes'),
                  ('⌘1 / ⌘2', 'lista / galeria', 'list / gallery'), ('⌘P', 'imprimir', 'print')]),
```

EQUIVALENCIAS (macOS → Pomar):

| pt | en |
|---|---|
| Notas → Notas (`macbook-notas`) | Notes → Notas (`macbook-notas`) |
| Nota Rápida (canto ativo, Fn+Q) → `macbook-notas --nota-rapida` | Quick Note (hot corner, Fn+Q) → `macbook-notas --nota-rapida` |
| Notas ▸ Formatar ▸ Checklist ▸ Mover Itens Marcados para o Fim → o mesmo (Formatar ▸ Mais) | Notes ▸ Format ▸ Checklist ▸ Move Checked Items to Bottom → the same (Formatar ▸ Mais) |
| Notas ▸ Compartilhar ▸ Exportar como PDF → o mesmo, mais .txt e .md | Notes ▸ Share ▸ Export as PDF → the same, plus .txt and .md |
| Notas no iCloud → só no computador (sem nuvem) | Notes in iCloud → local only (no cloud) |

## 6. Limitações

- Sem trancar com senha, pastas inteligentes, etiquetas, seções recolhíveis, desenho/rabisco, áudio e colaboração.
- A ordem das notas na lista é por data ou título (sem arrastar para reordenar), como no Mac.
