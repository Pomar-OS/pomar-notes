# Notas

O app Notas do macOS (Sequoia), feito em PyQt5, só local (sem nuvem). Binário: `macbook-notas`.

- **Três painéis**: Pastas (Notas, as suas, Notas Rápidas e Apagadas Recentemente), a lista de notas (título, data,
  primeira linha e miniatura da primeira imagem; Fixadas no alto e grupos Hoje / Ontem / 7 Dias / 30 Dias / mês)
  e o editor. Visualizar como Lista (⌘1) ou Galeria (⌘2). Arrastar uma nota até uma pasta move.
- **Editor**: Título (⇧⌘T), Cabeçalho (⇧⌘H), Subcabeçalho (⇧⌘J), Corpo (⇧⌘B), Monoespaçado (⇧⌘M); listas com
  marcadores, tracejada e numerada (⇧⌘7/8/9); checklist (⇧⌘L, ⇧⌘U marca; clique no círculo) com Formatar ▸ Mais ▸
  Mover Itens Marcados para o Fim; tabelas (⌥⌘T, linhas e colunas pelo botão direito); imagens coladas, arrastadas
  ou inseridas; links (⌘K, e endereços digitados viram link); cores de destaque do Sequoia (Roxo, Rosa, Laranja,
  Menta, Azul); recuo ⌘] / ⌘[. A primeira linha é o título; nota nova começa em Título; nota deixada vazia some.
- **Buscar** na nota (⌘F) e em todas (⌥⌘F); Fixar Nota; Ordenar Por edição, criação ou título.
- **Compartilhar**: Exportar como PDF, Texto (.txt) e Markdown (.md, com `- [x]`); Copiar; Imprimir (⌘P).
  Arquivo ▸ Importar para Notas: .txt, .md e .html.
- **Nota Rápida**: `macbook-notas --nota-rapida` abre uma janelinha que fica na frente, na pasta Notas Rápidas;
  retoma a última se foi editada há menos de 8 h. Uma instância só: chamar de novo reaproveita o processo.
- **Apagadas Recentemente**: 30 dias, depois some de vez (com os anexos). Notas apagadas abrem só para ler,
  com "Recuperar".
- **Não tem**: trancar notas com senha (fica para depois, por segurança), pastas inteligentes, etiquetas,
  seções recolhíveis e iCloud.

Dados: `~/.local/share/pomar/notas/notas.db` (SQLite em WAL, `synchronous=FULL`, gravação automática 0,6 s
depois de digitar) e `anexos/`. O estado da checklist vai numa coluna ao lado (o HTML do Qt não o guarda).
Preferências da janela: `~/.config/macbook-notas.json`. Claro/escuro seguem `~/.config/macbook-aparencia`.

Instalar: `sudo bash instalar.sh` (remover: `--remover`). Testes: `python3 teste_notas.py [/usr/local/bin/macbook-notas]`.
