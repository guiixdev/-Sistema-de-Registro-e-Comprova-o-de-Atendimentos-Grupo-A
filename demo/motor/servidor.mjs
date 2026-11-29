// PostgreSQL 16 embutido (PGlite) para a demonstracao da banca.
// Cria as tabelas com banco/01_criar_tabelas.sql, carrega dados/tratados/*.csv
// (o mesmo que banco/02 faz com \copy) e fica esperando comandos SQL.
// Protocolo: uma linha JSON por pedido {"sql": "..."}; responde uma linha JSON
// com o resultado de cada comando: {"campos": [...], "linhas": [...], "afetadas": n}
// ou {"erro": "ERROR: ...", "detalhe": "..."}.
// Uso (feito pelo demo_banca.py):  node demo/motor/servidor.mjs <raiz-do-repositorio>
import { PGlite } from '@electric-sql/pglite';
import fs from 'fs';
import path from 'path';
import readline from 'readline';

const raiz = process.argv[2] || '.';
const db = new PGlite();

function lerCsv(arquivo) {
  const txt = fs.readFileSync(arquivo, 'utf8');
  const linhas = []; let campo = '', linha = [], aspas = false;
  for (let i = 0; i < txt.length; i++) {
    const c = txt[i];
    if (aspas) {
      if (c === '"') { if (txt[i + 1] === '"') { campo += '"'; i++; } else aspas = false; } else campo += c;
    } else if (c === '"') aspas = true;
    else if (c === ',') { linha.push(campo); campo = ''; }
    else if (c === '\n') { linha.push(campo); linhas.push(linha); linha = []; campo = ''; }
    else if (c !== '\r') campo += c;
  }
  if (campo || linha.length) { linha.push(campo); linhas.push(linha); }
  return linhas;
}

function responder(obj) { process.stdout.write(JSON.stringify(obj) + '\n'); }

function valor(v) {
  if (v instanceof Date) return v.toISOString().slice(0, 10);
  return v;
}

// separa o texto em comandos pelo ';' fora de aspas e de comentarios
function comandos(sql) {
  const lista = []; let atual = '', aspas = false;
  const limpo = sql.split('\n').filter(l => !l.trim().startsWith('\\')).join('\n');
  for (let i = 0; i < limpo.length; i++) {
    const c = limpo[i];
    if (!aspas && c === '-' && limpo[i + 1] === '-') { while (i < limpo.length && limpo[i] !== '\n') i++; atual += '\n'; continue; }
    if (c === "'") aspas = !aspas;
    if (c === ';' && !aspas) { if (atual.trim()) lista.push(atual.trim()); atual = ''; continue; }
    atual += c;
  }
  if (atual.trim()) lista.push(atual.trim());
  return lista;
}

const inicio = Date.now();
await db.exec(fs.readFileSync(path.join(raiz, 'banco', '01_criar_tabelas.sql'), 'utf8'));
const cargas = {};
for (const t of ['profissional', 'familia', 'participante', 'oficina', 'frequencia', 'doacao', 'encaminhamento']) {
  const [cab, ...dados] = lerCsv(path.join(raiz, 'dados', 'tratados', t + '.csv'));
  const ph = cab.map((_, i) => '$' + (i + 1)).join(', ');
  await db.exec('BEGIN');
  let n = 0;
  for (const r of dados) {
    if (r.length === 1 && r[0] === '') continue;
    await db.query(`INSERT INTO ${t} (${cab.join(', ')}) VALUES (${ph})`, r.map(v => (v === '' ? null : v)));
    n++;
  }
  await db.exec('COMMIT');
  cargas[t] = n;
}
const versao = (await db.query('SELECT version() AS v')).rows[0].v;
responder({ pronto: true, versao, cargas, ms: Date.now() - inicio });

const rl = readline.createInterface({ input: process.stdin });
for await (const linha of rl) {
  if (!linha.trim()) continue;
  const { sql } = JSON.parse(linha);
  const resultados = [];
  for (const cmd of comandos(sql)) {
    const tipo = cmd.replace(/^\s+/, '').split(/\s+/)[0].toUpperCase();
    try {
      const r = await db.query(cmd);
      resultados.push({ tipo, campos: r.fields.map(f => f.name), linhas: r.rows.map(x => Object.values(x).map(valor)),
                        afetadas: r.affectedRows ?? 0 });
    } catch (e) {
      resultados.push({ tipo, erro: 'ERROR:  ' + e.message, detalhe: e.detail ? 'DETAIL:  ' + e.detail : '' });
    }
  }
  responder({ resultados });
}
