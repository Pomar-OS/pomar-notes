#!/usr/bin/env python3
"""Testes do Notas, sem tela: banco (ida e volta, título pela primeira linha, Apagadas Recentemente com 30 dias),
checklist (estado guardado, Mover Itens Marcados para o Fim), estilos, busca, fixar, ordem, imagens, links,
exportar (PDF, .txt, .md), importar (.txt, .md, .html), galeria e a Nota Rápida.
Uso: python3 teste_notas.py [caminho/do/notas]     SO=trecho filtra os casos; DEPURAR=1 mostra o erro."""
import os
import shutil
import sys
import tempfile
import time
import traceback
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

TMP = tempfile.mkdtemp(prefix='teste-notas-')
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ['HOME'] = TMP
os.environ['XDG_DATA_HOME'] = os.path.join(TMP, 'dados')
os.environ['XDG_CONFIG_HOME'] = os.path.join(TMP, 'config')
os.environ['MACBOOK_APARENCIA'] = 'claro'
os.environ['MACBOOK_NOTAS_SERVIDOR'] = 'teste-notas-' + str(os.getpid())
APP = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name('notas.py'))
casos = []


def caso(f):
    casos.append(f)
    return f


def main():
    from PyQt5.QtCore import QMimeData, Qt
    from PyQt5.QtGui import QColor, QImage, QTextBlockFormat, QTextCursor
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv)
    spec = spec_from_file_location('notas', str(APP), loader=SourceFileLoader('notas', str(APP)))
    N = module_from_spec(spec)
    spec.loader.exec_module(N)
    n_banco = [0]

    def banco():
        n_banco[0] += 1
        return N.Banco(os.path.join(TMP, f'b{n_banco[0]}'))

    def escrever(ed, texto):
        c = ed.textCursor()
        c.movePosition(QTextCursor.End)
        ed.setTextCursor(c)
        ed.textCursor().insertText(texto)

    def selecionar_blocos(ed, a, b):
        doc = ed.document()
        c = QTextCursor(doc.findBlockByNumber(a))
        fim = doc.findBlockByNumber(b)
        c.setPosition(fim.position() + fim.length() - 1, QTextCursor.KeepAnchor)
        ed.setTextCursor(c)

    @caso
    def banco_ida_e_volta_e_titulo():
        b = banco()
        assert N.titulo_de('\n  \nCompras da semana\nPão') == 'Compras da semana'
        assert N.previa_de('Compras\n\nPão e leite') == 'Pão e leite'
        i = b.nova_nota(N.PASTA_NOTAS, '<p>Oi</p>', 'Oi\nmundo', [[1, 2]])
        b.gravar(i, '<p>x</p>', 'Título novo\nsegunda linha', [[2, 1]])
        b2 = N.Banco(b.dir)
        n = b2.nota(i)
        assert n['titulo'] == 'Título novo' and n['marcas'] == [[2, 1]] and n['html'] == '<p>x</p>'
        assert b2.db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
        p = b2.nova_pasta('Receitas')
        assert b2.nova_pasta('Receitas') != p and [x['nome'] for x in b2.pastas()] == ['Notas', 'Receitas',
                                                                                         'Receitas 2']
        b2.mover(i, p)
        assert [x['id'] for x in b2.notas(p)] == [i] and b2.pastas()[1]['conta'] == 1

    @caso
    def apagadas_recentemente_30_dias():
        b = banco()
        agora = time.time()
        p = b.nova_pasta('Trabalho')
        a = b.nova_nota(p, '', 'velha')
        c = b.nova_nota(p, '', 'recente')
        b.apagar(a, agora=agora - 31 * 86400)
        b.apagar(c, agora=agora - 2 * 86400)
        assert b.conta_apagadas() == 2 and not b.notas(p)
        assert b.expirar(agora) == 1 and b.nota(a) is None and b.nota(c)
        b.recuperar(c)
        assert b.nota(c)['pasta'] == p and b.nota(c)['apagada'] is None, 'não voltou para a pasta de origem'
        b.apagar(c)
        b.apagar(c)                                     # apagar dentro de Apagadas: some de vez
        assert b.nota(c) is None
        d = b.nova_nota(p, '', 'na pasta')
        assert b.apagar_pasta(p) and b.nota(d)['apagada'] and not b.pasta(p)
        b.recuperar(d)
        assert b.nota(d)['pasta'] == N.PASTA_NOTAS
        assert not b.apagar_pasta(N.PASTA_NOTAS)

    @caso
    def busca_fixar_e_ordem():
        b = banco()
        a = b.nova_nota(texto='Bolo de cenoura\ncom cobertura', quando=100)
        c = b.nova_nota(texto='Árvore de Natal', quando=200)
        d = b.nova_nota(texto='Agenda', quando=300)
        assert [x['id'] for x in b.notas(busca='arvore')] == [c], 'busca sem acento'
        assert [x['id'] for x in b.notas(busca='bolo cobertura')] == [a]
        assert [x['id'] for x in b.notas()] == [d, c, a]
        b.fixar(a)
        assert [x['id'] for x in b.notas()] == [a, d, c]
        assert [x['titulo'] for x in b.notas(ordem='titulo')] == ['Bolo de cenoura', 'Agenda', 'Árvore de Natal']

    @caso
    def janela_cria_titulo_e_grava():
        b = banco()
        j = N.Janela(b)
        j.show()
        i = j.nova_nota()
        assert j.ed.estilo_atual() == 'titulo', 'nota nova não começa em Título'
        escrever(j.ed, 'Viagem de férias')
        from PyQt5.QtTest import QTest
        QTest.keyClick(j.ed, Qt.Key_Return)
        assert j.ed.estilo_atual() == 'corpo', 'depois do título não veio o corpo'
        escrever(j.ed, 'Levar protetor solar')
        j.salvar()
        n = b.nota(i)
        assert n['titulo'] == 'Viagem de férias' and 'protetor' in n['texto']
        assert j.lista.currentItem().data(Qt.UserRole) == i
        # nota nova deixada em branco some ao sair dela
        vazia = j.nova_nota()
        j.lista.setCurrentRow(next(k for k in range(j.lista.count()) if j.lista.item(k).data(Qt.UserRole) == i))
        app.processEvents()
        assert b.nota(vazia) is None, 'a nota vazia ficou'
        j.fixar_nota(i)
        assert b.nota(i)['fixada'] and j.lista.item(0).text() == 'Fixadas'
        j.close()

    @caso
    def checklist_guarda_estado_e_reordena():
        b = banco()
        j = N.Janela(b)
        j.show()
        i = j.nova_nota()
        escrever(j.ed, 'Compras\nPão\nLeite\nCafé\nOvos')
        selecionar_blocos(j.ed, 1, 4)
        j.ed.estilo('checklist')
        assert j.ed.estilo_atual() == 'checklist'
        for n in (1, 3):                               # marca Pão e Café
            c = QTextCursor(j.ed.document().findBlockByNumber(n))
            j.ed.setTextCursor(c)
            j.ed.marcar_item()
        j.ed.mover_marcados_para_o_fim()
        doc = j.ed.document()
        textos = [doc.findBlockByNumber(k).text() for k in range(1, 5)]
        marcas = [doc.findBlockByNumber(k).blockFormat().marker() for k in range(1, 5)]
        assert textos == ['Leite', 'Ovos', 'Pão', 'Café'], textos
        C, U = QTextBlockFormat.MarkerType.Checked, QTextBlockFormat.MarkerType.Unchecked
        assert marcas == [U, U, C, C], marcas
        j.ed.document().setModified(True)
        j.salvar()
        assert b.nota(i)['marcas'] == [[1, 1], [2, 1], [3, 2], [4, 2]], b.nota(i)['marcas']
        j.abrir_nota(None)
        j.abrir_nota(i)                                   # recarrega do banco
        assert j.ed.document().findBlockByNumber(3).blockFormat().marker() == C, 'perdeu o estado ao recarregar'
        # Enter num item marcado cria um item desmarcado
        c = QTextCursor(j.ed.document().findBlockByNumber(4))
        c.movePosition(QTextCursor.EndOfBlock)
        j.ed.setTextCursor(c)
        from PyQt5.QtTest import QTest
        QTest.keyClick(j.ed, Qt.Key_Return)
        assert j.ed.textCursor().blockFormat().marker() == U
        j.ed.apagar_marcados()
        assert 'Pão' not in j.ed.toPlainText() and 'Leite' in j.ed.toPlainText()
        md = j.ed.document().toMarkdown()
        assert '- [ ] Leite' in md, md
        # clicar no círculo marca (o próprio Qt troca o estado)
        b1 = j.ed.document().findBlockByNumber(1)
        r = j.ed.document().documentLayout().blockBoundingRect(b1)
        x = int(r.x() + b1.layout().lineAt(0).x() - 12)
        y = int(r.y() + b1.layout().lineAt(0).height() / 2 - j.ed.verticalScrollBar().value())
        QTest.mouseClick(j.ed.viewport(), Qt.LeftButton, Qt.NoModifier, __import__('PyQt5.QtCore').QtCore.QPoint(x, y))
        assert j.ed.document().findBlockByNumber(1).blockFormat().marker() == C, 'clique no círculo não marcou'
        assert not j.ed.viewport().grab().isNull()
        j.close()

    @caso
    def estilos_listas_e_tabela():
        b = banco()
        ed = N.Editor(b)
        ed.resize(500, 400)
        escrever(ed, 'Título\nCabeçalho\ncódigo\nitem a\nitem b')
        for n, est in ((0, 'titulo'), (1, 'cabecalho'), (2, 'mono')):
            ed.setTextCursor(QTextCursor(ed.document().findBlockByNumber(n)))
            ed.estilo(est)
            assert ed.estilo_atual() == est, (est, ed.estilo_atual())
        assert ed.document().findBlockByNumber(0).blockFormat().headingLevel() == 1
        selecionar_blocos(ed, 3, 4)
        ed.estilo('tracejada')
        assert ed.estilo_atual() == 'tracejada'
        ed.estilo('numerada')
        assert ed.estilo_atual() == 'numerada'
        ed.estilo('numerada')                               # de novo: desfaz
        assert ed.estilo_atual() == 'corpo'
        html = ed.toHtml()
        d = N.QTextDocument()
        d.setHtml(html)
        assert d.findBlockByNumber(0).blockFormat().headingLevel() == 1 and '<pre' in html
        ed.setTextCursor(QTextCursor(ed.document().findBlockByNumber(2)))
        ed.estilo('corpo')
        assert not ed._e_mono(ed.document().findBlockByNumber(2)), 'Corpo não tirou o monoespaçado'
        c = ed.textCursor()
        c.movePosition(QTextCursor.End)
        ed.setTextCursor(c)
        t = ed.inserir_tabela()
        assert t.rows() == 3 and t.columns() == 3
        ed.setTextCursor(t.cellAt(0, 0).firstCursorPosition())
        ed.mudar_tabela('linha_abaixo')
        ed.mudar_tabela('coluna_depois')
        assert t.rows() == 4 and t.columns() == 4
        ed.mudar_tabela('apagar_coluna')
        assert t.columns() == 3

    @caso
    def links_imagens_e_destaque():
        b = banco()
        j = N.Janela(b)
        j.show()
        i = j.nova_nota()
        escrever(j.ed, 'Links\nveja www.exemplo.org')
        from PyQt5.QtTest import QTest
        QTest.keyClick(j.ed, Qt.Key_Space)
        c = QTextCursor(j.ed.document().findBlockByNumber(1))
        c.setPosition(c.position() + 7)
        assert c.charFormat().anchorHref() == 'https://www.exemplo.org', c.charFormat().anchorHref()
        j.pedir_link('Pomar', 'pomar.example')
        assert 'href="https://pomar.example"' in j.ed.toHtml()
        img = QImage(300, 200, QImage.Format_RGB32)
        img.fill(QColor('#ff9500'))
        m = QMimeData()
        m.setImageData(img)
        j.ed.insertFromMimeData(m)
        j.salvar()
        n = b.nota(i)
        nome = N.primeira_imagem(n['html'])
        assert nome and os.path.exists(os.path.join(b.anexos, nome)), 'a imagem não foi para anexos/'
        assert not j.ed.loadResource(2, N.QUrl('anexo:' + nome)).isNull()
        assert j.miniatura(nome, 44) is not None
        # destaque do Sequoia
        c = QTextCursor(j.ed.document().findBlockByNumber(0))
        c.select(QTextCursor.BlockUnderCursor)
        j.ed.setTextCursor(c)
        j.destacar('#AF52DE')
        cc = QTextCursor(j.ed.document().findBlockByNumber(0))
        cc.setPosition(cc.position() + 2)
        assert cc.charFormat().foreground().color().name() == '#af52de'
        j.destacar(None)
        cc = QTextCursor(j.ed.document().findBlockByNumber(0))
        cc.setPosition(cc.position() + 2)
        assert cc.charFormat().foreground().style() == Qt.NoBrush
        # apagar de vez leva o anexo
        j.apagar_nota(i)
        b.apagar(i)
        assert not os.path.exists(os.path.join(b.anexos, nome))
        j.close()

    @caso
    def exportar_e_importar():
        b = banco()
        ed = N.Editor(b)
        escrever(ed, 'Mercado\nArroz\nFeijão')
        selecionar_blocos(ed, 1, 2)
        ed.estilo('checklist')
        ed.setTextCursor(QTextCursor(ed.document().findBlockByNumber(1)))
        ed.marcar_item()
        i = b.nova_nota(N.PASTA_NOTAS, ed.toHtml(), ed.toPlainText(), ed.marcas())
        n = b.nota(i)
        d = os.path.join(TMP, 'export')
        os.makedirs(d, exist_ok=True)
        N.exportar(n, b, os.path.join(d, 'm.md'))
        md = open(os.path.join(d, 'm.md'), encoding='utf-8').read()
        assert '- [x] Arroz' in md and '- [ ] Feijão' in md, md
        N.exportar(n, b, os.path.join(d, 'm.txt'))
        assert open(os.path.join(d, 'm.txt'), encoding='utf-8').read().startswith('Mercado')
        N.exportar(n, b, os.path.join(d, 'm.pdf'))
        assert open(os.path.join(d, 'm.pdf'), 'rb').read(5) == b'%PDF-'
        with open(os.path.join(d, 'a.md'), 'w', encoding='utf-8') as f:
            f.write('# Plano\n\n- [x] feito\n- [ ] por fazer\n')
        with open(os.path.join(d, 'b.html'), 'w', encoding='utf-8') as f:
            f.write('<h1>Página</h1><p>corpo <b>forte</b></p>')
        with open(os.path.join(d, 'c.txt'), 'w', encoding='utf-8') as f:
            f.write('Texto simples\nlinha 2')
        ids = [N.importar(os.path.join(d, x), b) for x in ('a.md', 'b.html', 'c.txt')]
        notas = [b.nota(x) for x in ids]
        assert [x['titulo'] for x in notas] == ['Plano', 'Página', 'Texto simples']
        assert notas[0]['marcas'] == [[1, 2], [2, 1]], notas[0]['marcas']

    @caso
    def galeria_e_busca_em_todas():
        b = banco()
        p = b.nova_pasta('Trabalho')
        b.nova_nota(p, '', 'Relatório anual\nnúmeros')
        b.nova_nota(N.PASTA_NOTAS, '', 'Receita de bolo')
        j = N.Janela(b)
        j.show()
        j.busca.setText('relatorio')
        notas = [j.lista.item(k) for k in range(j.lista.count()) if j.lista.item(k).data(Qt.UserRole + 1) == 'nota']
        assert len(notas) == 1 and j.cache[notas[0].data(Qt.UserRole)]['titulo'] == 'Relatório anual'
        j.busca.clear()
        j.ver_galeria(True)
        assert j.lista.viewMode() == N.QListView.IconMode and not j.direita.isVisible()
        assert not j.grab().isNull()
        j.ver_galeria(False)
        assert j.direita.isVisible()
        j.barra_busca.abrir()
        j.barra_busca.campo.setText('bolo')
        assert j.ed.buscas and 'encontrada' in j.barra_busca.conta.text()
        j.barra_busca.fechar()
        os.environ['MACBOOK_APARENCIA'] = 'escuro'
        j._aparencia()
        assert N.cores()['papel'].lightness() < 60
        os.environ['MACBOOK_APARENCIA'] = 'claro'
        j.close()

    @caso
    def nota_rapida():
        b = banco()
        w = N.abrir_rapida(b)
        escrever(w.ed, 'Ideia rápida\nligar para o Zé')
        w.salvar()
        assert w.ident and b.nota(w.ident)['pasta'] == N.PASTA_RAPIDAS
        assert [x['nome'] for x in b.pastas()][-1] == 'Notas Rápidas'
        ident = w.ident
        w.close()
        w2 = N.abrir_rapida(b)
        assert w2.ident == ident, 'não retomou a última Nota Rápida'
        w2.close()
        w3 = N.abrir_rapida(b, agora=time.time() + 9 * 3600)
        assert w3.ident is None, 'depois de 8 h devia começar outra'
        w3.close()
        assert len(b.notas(N.PASTA_RAPIDAS)) == 1, 'nota rápida vazia ficou gravada'

    so = os.environ.get('SO', '')
    sel = [c for c in casos if so in c.__name__]
    ok = 0
    for c in sel:
        try:
            c()
            ok += 1
            print(f'OK    notas: {c.__name__.replace("_", " ")}')
        except Exception as e:
            print(f'FALHA notas: {c.__name__.replace("_", " ")}\n        → {e!r}')
            if os.environ.get('DEPURAR'):
                traceback.print_exc()
    print(f'== Notas: {ok}/{len(sel)} OK')
    shutil.rmtree(TMP, ignore_errors=True)
    sys.stdout.flush()
    os._exit(0 if ok == len(sel) else 1)


if __name__ == '__main__':
    main()
