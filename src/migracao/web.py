"""Estação de embarque do ARA 626: plataforma, quadro de partidas e malas
etiquetadas por serviço. HTML/CSS/JS inline, sem CDN nem fonte externa."""

PAGINA = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 626 · Migração de Contas — estação de embarque</title>
<style>
*{box-sizing:border-box} body{margin:0;font-family:Georgia,'Times New Roman',serif;
background:linear-gradient(#2b3a4a 0 210px,#57452e 210px 100%);color:#2e2114}
.quadro{max-width:980px;margin:26px auto 0;background:#17222d;color:#f2d492;
border:6px solid #0d141c;border-radius:8px;padding:16px 22px;
box-shadow:0 10px 28px rgba(0,0,0,.45)}
.quadro h1{margin:0;font-size:27px;letter-spacing:2px;text-align:center}
.quadro p{margin:6px 0 0;text-align:center;color:#cdbb8d;font-style:italic}
.partidas{display:flex;justify-content:space-between;gap:12px;margin-top:14px;
font-family:'Courier New',monospace;font-size:14px;color:#ffe9ad;
border-top:1px dashed #5b6b7a;padding-top:10px;flex-wrap:wrap}
.plataforma{max-width:980px;margin:0 auto;padding:26px 18px 40px}
.trilho{height:14px;background:repeating-linear-gradient(90deg,#3a2c1c 0 26px,
transparent 26px 52px),linear-gradient(#8b8f94,#5c6066);border-radius:3px;
margin:6px 0 22px}
.malas{display:flex;gap:18px;flex-wrap:wrap;align-items:flex-end}
.mala{width:158px;border-radius:14px;padding:14px 12px 12px;cursor:pointer;
border:3px solid rgba(0,0,0,.35);color:#fff8ea;position:relative;
box-shadow:0 8px 16px rgba(0,0,0,.35);transition:transform .15s}
.mala:hover,.mala.sel{transform:translateY(-8px) rotate(-1deg)}
.mala:before{content:"";position:absolute;top:-16px;left:48px;width:56px;height:14px;
border:5px solid #3a2c1c;border-bottom:none;border-radius:12px 12px 0 0}
.mala .cinta{position:absolute;top:0;bottom:0;left:70px;width:16px;
background:rgba(0,0,0,.28)}
.etiqueta{background:#f7efda;color:#43331d;border-radius:4px;padding:7px 8px;
transform:rotate(-3deg);box-shadow:0 2px 5px rgba(0,0,0,.3);position:relative}
.etiqueta b{display:block;font-size:16px;text-transform:capitalize}
.etiqueta span{font-size:12px}
.mala .qtd{font-size:30px;font-weight:bold;margin-top:10px;position:relative}
.mala .status{font-family:'Courier New',monospace;font-size:12px;
text-transform:uppercase;letter-spacing:1px;position:relative}
.bilhete{background:#f7efda;border:2px dashed #8a6f45;border-radius:6px;
margin-top:26px;padding:18px 22px;display:grid;grid-template-columns:1fr 1fr;
gap:8px 30px}
.bilhete h2{grid-column:1/-1;margin:0;font-size:20px}
.bilhete ul{margin:4px 0;padding-left:20px}
.controles{display:flex;gap:12px;flex-wrap:wrap;align-items:end;margin-top:22px;
background:#f7efda;border-radius:6px;padding:16px 20px}
label{font-size:14px;display:block} select,button,textarea{font:inherit}
select{padding:7px;border:2px solid #8a6f45;border-radius:4px;background:#fff}
button{background:#7a2e2e;color:#fff8ea;border:none;border-radius:5px;
padding:10px 18px;cursor:pointer;font-weight:bold}
button:hover{background:#963a3a}
#plano{white-space:pre-wrap;font-family:'Courier New',monospace;font-size:14px;
background:#17222d;color:#ffe9ad;border-radius:6px;padding:16px 20px;
margin-top:16px;display:none}
.rodape{color:#e8d9b8;text-align:center;font-style:italic;margin-top:20px}
@media(max-width:640px){.bilhete{grid-template-columns:1fr}}
</style></head><body>
<div class="quadro">
<h1>ESTAÇÃO DE EMBARQUE · ARA 626</h1>
<p>Migração de Contas — troque de serviço levando seus dados, mala a mala</p>
<div class="partidas"><span id="rota">GOOGLE → PROTON</span>
<span id="resumo">carregando inventário…</span>
<span>SIMULAÇÃO LOCAL · NADA SAI DA MÁQUINA</span></div>
</div>
<div class="plataforma">
<div class="trilho"></div>
<div class="malas" id="malas"></div>
<div class="bilhete"><h2 id="bilhete-titulo">Bilhete da mala</h2>
<div id="bilhete-itens">Clique numa mala para ver o que vai dentro.</div>
<div id="bilhete-nota"></div></div>
<div class="controles">
<div><label for="de">Partida (origem)</label><select id="de"></select></div>
<div><label for="para">Destino</label><select id="para"></select></div>
<button id="btn-plano">Carimbar plano de mudança</button>
</div>
<div id="plano"></div>
<p class="rodape">Senhas só aparecem mascaradas (••••1234). A mudança de
verdade é exportar de um serviço e importar no outro — aqui você confere
o inventário e o plano antes de embarcar.</p>
</div>
<script>
const CORES={contatos:"#7a2e2e",agenda:"#2e5d7a",favoritos:"#b07a1e",
notas:"#4a6b2e",emails:"#5b4a8a",senhas:"#6b2e5d",registros:"#555"};
let demo=null;
function esc(s){const d=document.createElement("div");d.textContent=s;return d.innerHTML}
fetch("/api/demo").then(r=>r.json()).then(d=>{
 demo=d;
 document.getElementById("rota").textContent=(d.de+" → "+d.para).toUpperCase();
 document.getElementById("resumo").textContent=d.total+" itens · "+d.unicos+
  " únicos · "+d.duplicados+" duplicado · "+d.conflitos+" em conflito";
 const caixa=document.getElementById("malas");
 d.malas.forEach((m,i)=>{
  const el=document.createElement("div");el.className="mala";
  el.style.background=CORES[m.categoria]||"#555";
  el.style.height=(150+m.itens*14)+"px";
  el.innerHTML='<div class="cinta"></div><div class="etiqueta"><b>'+
   esc(m.categoria)+'</b><span>'+esc(m.formatos.join(", "))+' · '+
   m.bytes+' bytes</span></div><div class="qtd">'+m.itens+
   '</div><div class="status">'+esc(m.status)+'</div>';
  el.onclick=()=>abrirMala(m,el);caixa.appendChild(el);
  if(i===0)abrirMala(m,el);
 });
});
function abrirMala(m,el){
 document.querySelectorAll(".mala").forEach(x=>x.classList.remove("sel"));
 el.classList.add("sel");
 document.getElementById("bilhete-titulo").textContent=
  "Bilhete · mala de "+m.categoria+" ("+m.status+")";
 const itens=demo.itens.filter(i=>i.categoria===m.categoria);
 document.getElementById("bilhete-itens").innerHTML="<ul>"+itens.map(i=>
  "<li><b>"+esc(i.titulo)+"</b> — "+esc(i.detalhe)+"</li>").join("")+"</ul>";
 document.getElementById("bilhete-nota").innerHTML="<p>"+esc(m.nota)+"</p>"+
  (m.categoria==="senhas"?"<p>Mascaradas: "+
   demo.senhas_mascaradas.map(esc).join(", ")+"</p>":"");
}
fetch("/api/servicos").then(r=>r.json()).then(s=>{
 const de=document.getElementById("de"),para=document.getElementById("para");
 Object.entries(s.servicos).forEach(([cod,info])=>{
  de.add(new Option(info.nome,cod));para.add(new Option(info.nome,cod));});
 de.value="google";para.value="proton";
});
document.getElementById("btn-plano").onclick=()=>{
 fetch("/api/plano",{method:"POST",headers:{"Content-Type":"application/json"},
  body:JSON.stringify({de:document.getElementById("de").value,
   para:document.getElementById("para").value})})
 .then(r=>r.json()).then(p=>{
  const el=document.getElementById("plano");el.style.display="block";
  if(p.erro){el.textContent="⚠ "+p.erro;return}
  el.textContent="PLANO "+p.de+" → "+p.para+"\\n"+
   p.malas.map(m=>"  "+m.categoria+": "+m.itens+" item(ns) → "+m.status+
    " — "+m.nota).join("\\n")+"\\n"+p.passos.join("\\n")+
   "\\nTempo estimado de transferência: "+p.segundos_estimados+" s";
 });
};
</script></body></html>
"""
