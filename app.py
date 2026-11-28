"""Flask 工具箱 v5.2 - 按需加载版 + 状态页 + GitHub 自动部署
- 首次只加载默认工具 JSON，其他 7 个工具点到才 fetch /tool/<name> 拉片段，拉过一次缓存
- 全部弹窗换成自隐藏 Toast 提示框
- 全部功能：左侧输入、右侧输出（无上下样式），输出区统一用 jright + jright-head
- JSON 格式化：默认左右版本、JSON高亮、显示数据类型、显示数组角标，Demo 默认简单示例
  工具栏只剩：JSON压缩 | 展开 | 折叠 | 清空 | 复制，按钮颜色区分
- JSON 树形查看器仿 sojson.com/simple_json.html
- /status：状态页（版本、运行时长、工具列表，不含敏感信息）
- /deploy：GitHub webhook，push 到 main 后自动 git pull，有更新就重启
  需设环境变量 GITHUB_WEBHOOK_SECRET（与 GitHub webhook 的 Secret 一致），
  重启命令默认走 supervisor（Uppcoder 的 framework 程序），可用 DEPLOY_RESTART_CMD 改

跑法：pip install -r requirements.txt && python app.py
Nodaroo：把 app.py + requirements.txt 传到 /home/container/ 根目录，
PY_FILE=app.py，REQUIREMENTS_FILE=requirements.txt，启动即可。
Uppcoder：仓库克隆到 ~/app，pip 装依赖，supervisor.d 里加 framework 程序，nginx /app/ 反代 8000。
端口：优先读 PORT / SERVER_PORT，否则 8000。
"""
import base64
import gzip
import hashlib
import hmac
import json
import os
import secrets
import shlex
import string
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)
APP_VERSION = "5.2"  # 改版就升，/tool/* 缓存按版本走
START_TIME = time.time()

INDEX_HTML = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Flask 工具箱</title>
<style>
*{box-sizing:border-box}
html,body{height:100%}
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;width:100%;max-width:980px;margin:0 auto;padding:12px 16px;line-height:1.6;color:#222;height:100vh;overflow:hidden;display:flex;flex-direction:column}
h1{font-size:24px;margin:0 0 6px;flex:none}
body>p.muted{margin:0 0 8px;flex:none}
.tabs{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0;flex:none}
.tabs button{padding:8px 14px;background:#f3f4f6;color:#222;border:1px solid #e5e7eb;border-radius:999px;cursor:pointer;font-size:14px}
.tabs button.active{background:#2563eb;color:#fff;border-color:#2563eb}
.tool{display:none}.tool.active{display:flex;flex-direction:column;flex:1;min-height:0}
#tool-container{display:flex;flex-direction:column;flex:1;min-height:0}
.tool.active>p.muted{flex:none;margin:8px 0 0}
textarea,input[type=text],input[type=number]{width:100%;box-sizing:border-box;padding:9px;border:1px solid #d1d5db;border-radius:8px;font-size:14px}
textarea{min-height:140px;font-family:ui-monospace,Consolas,monospace}
button.submit{padding:9px 18px;background:#2563eb;color:#fff;border:0;border-radius:8px;cursor:pointer;font-size:14px;margin-top:12px}
button.submit:hover{background:#1d4ed8}
pre{background:#fff;padding:12px;margin:0;overflow:auto;white-space:pre-wrap;word-break:break-all;min-height:40px}
label{display:block;margin:10px 0 4px;font-weight:600;font-size:14px}
.muted{color:#6b7280;font-size:13px}
.radio label{display:inline;font-weight:400;margin-right:16px}
/* 自隐藏 Toast，替代全部弹窗 */
.toast{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%) scale(.96);background:rgba(0,0,0,.78);color:#fff;padding:14px 28px;border-radius:8px;font-size:16px;z-index:9999;opacity:0;transition:opacity .25s,transform .25s;pointer-events:none;white-space:nowrap}
.toast.show{opacity:1;transform:translate(-50%,-50%) scale(1)}
/* 左右布局：左侧输入、右侧输出 */
.jwrap{display:flex;gap:12px;align-items:stretch;flex:1;min-height:0}
.jleft,.jright{flex:1 1 0;min-width:0;height:100%;min-height:0}
.jleft{display:flex;flex-direction:column}
.jleft textarea{flex:1;height:auto;min-height:0;max-height:none;width:100%;resize:none;overflow:auto}
.jright{overflow:auto;border:1px solid #d1d5db;border-radius:8px;background:#fff}
.jright-head{background:#4b5563;color:#fff;padding:8px 12px;font-size:14px;position:sticky;top:0;z-index:2}
@media (max-width:700px){body{overflow:hidden;height:100vh}.tool.active{display:flex;flex-direction:column;flex:1;min-height:0}.jwrap{flex-direction:column;overflow:hidden;flex:1;min-height:0;height:auto;gap:8px}.jleft{flex:none;height:auto;width:100%;overflow:visible}.jleft textarea{height:200px;flex:none}.jright{flex:1;min-height:0;height:auto;width:100%}}
.jout{font-family:ui-monospace,Consolas,monospace;font-size:14px}
/* JSON 工具栏：只剩 5 个按钮，颜色区分 */
.jtoolbar{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0;align-items:center}
/* 隐藏所有滚动条（仍可滚动，只是不显示轨道）：解决窄屏下 jwrap / 页面出现滚动条 */
html,body,.jwrap,.jright,.jleft textarea,.json-tree{scrollbar-width:none;-ms-overflow-style:none}
html::-webkit-scrollbar,body::-webkit-scrollbar,.jwrap::-webkit-scrollbar,.jright::-webkit-scrollbar,.jleft textarea::-webkit-scrollbar,.json-tree::-webkit-scrollbar{display:none;width:0;height:0}
.jtoolbar button{padding:7px 14px;color:#fff;border:0;border-radius:6px;cursor:pointer;font-size:13px}
.btn-compress{background:#14b8a6}
.btn-compress.active{background:#0f766e}
.btn-expand{background:#2563eb}
.btn-collapse{background:#64748b}
.btn-clear{background:#f97316}
.btn-copy{background:#16a34a}
/* JSON 输入框随窗口高度自适应 */
#tool-json .jleft .jtoolbar{margin:0 0 8px;flex:none}
.json-tree{font-family:ui-monospace,Consolas,monospace;font-size:14px;line-height:1.75;padding:12px;white-space:nowrap}
.jkey{color:#1d4ed8}
.jstr{color:#15803d}
.jnum{color:#c2410c}
.jbool{color:#7c3aed}
.jnull{color:#9ca3af;font-style:italic}
.jtoggle{cursor:pointer;color:#6b7280;user-select:none;display:inline-block;width:16px;text-align:center}
.jtype{color:#9ca3af;font-size:11px;background:#f3f4f6;border-radius:4px;padding:1px 5px;margin-left:5px}
.jidx{color:#6b7280}
.jchildren{margin-left:18px;border-left:1px dotted #e5e7eb;padding-left:6px}
.jchildren.hidden{display:none}
.jbrace{cursor:pointer;color:#374151}
.jcount{color:#9ca3af}
.jerr{color:#dc2626;padding:12px;font-family:monospace;white-space:pre-wrap}
.jplain{font-family:monospace;font-size:14px;padding:12px;white-space:pre-wrap;word-break:break-all}
</style></head><body>
<h1>🧰 Flask 工具箱</h1>
<p class="muted">AJAX 单页版 · 左侧输入、右侧输出 · <a href="status">状态页</a> · <a href="/health" target="_blank">/health</a></p>
<div id="toast" class="toast"></div>
<div class="tabs" id="tabs">
  <button data-tool="json" class="active">JSON 格式化</button>
  <button data-tool="timestamp">时间戳</button>
  <button data-tool="base64">Base64</button>
  <button data-tool="hash">Hash</button>
  <button data-tool="uuid">UUID</button>
  <button data-tool="password">密码生成</button>
  <button data-tool="url">URL 编解码</button>
  <button data-tool="text">文本工具</button>
</div>

<div id="tool-container">
<div class="tool active" id="tool-json">
  <div class="jwrap">
    <div class="jleft">
      <div class="jtoolbar">
        <button id="btn-min" class="btn-compress" onclick="toggleCompress()">JSON压缩</button>
        <button class="btn-expand" onclick="expandAll()">展开</button>
        <button class="btn-collapse" onclick="collapseAll()">折叠</button>
        <button class="btn-clear" onclick="clearJson()">🗑 清空</button>
        <button class="btn-copy" onclick="copyJson()">复制</button>
      </div>
      <textarea id="json-in" placeholder='{"title": "json在线解析", "功能": ["JSON美化", "高亮显示"]}'></textarea>
    </div>
    <div class="jright"><div class="jright-head">结果输出</div><div id="json-tree" class="json-tree">在左侧输入 JSON…</div></div>
  </div>
  <p class="muted">提示：点 ▾ / ▸ 或 { } [ ] 可以展开 / 折叠任意一层；默认已开启高亮、显示数据类型、显示数组角标。</p>
</div>

</div>

<script>
/* 自隐藏 Toast，替代全部弹窗 */
let _toastTimer = null;
function showToast(msg){
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(()=>t.classList.remove('show'), 2000);
}
function val(id){return document.getElementById(id).value;}
function radio(name){return document.querySelector('input[name="'+name+'"]:checked').value;}
function show(outId, text){document.getElementById(outId).textContent = text;}
async function callApi(name, data, outId){
  show(outId, '处理中…');
  try{
    const r = await fetch('/api/'+name, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(data)});
    const j = await r.json();
    show(outId, j.ok ? j.result : '❌ ' + j.error);
  }catch(e){ show(outId, '❌ 请求失败：' + e); }
}
async function loadUuid(){
  const n = document.getElementById('uuid-n').value || 5;
  show('uuid-out', '生成中…');
  try{
    const r = await fetch('/api/uuid?n='+encodeURIComponent(n));
    const j = await r.json();
    show('uuid-out', j.ok ? j.result : '❌ ' + j.error);
  }catch(e){ show('uuid-out', '❌ 请求失败：' + e); }
}
const loadedTools = {json:true};
let toolCache = {}, prefetchStarted = false;
function insertTool(name, html){
  document.getElementById('tool-container').insertAdjacentHTML('beforeend', html);
  loadedTools[name]=true;
  initTool(name);
}
function prefetchAll(){
  if(prefetchStarted) return; prefetchStarted = true;
  fetch('/tool/all?v='+'5.1').then(r=>r.json()).then(j=>{
    if(j.ok) toolCache = j.tools || {};
  }).catch(()=>{});
}
function schedulePrefetch(){
  if('requestIdleCallback' in window) requestIdleCallback(prefetchAll, {timeout:2000});
  else setTimeout(prefetchAll, 300);
}
async function initTool(name){
  if(name==='timestamp'){
    try{ const r=await fetch('/api/now'); const j=await r.json(); const el=document.getElementById('now-line'); if(j.ok && el) el.textContent='现在：Unix 秒 '+j.result; }catch(e){}
  } else if(name==='uuid'){ loadUuid(); }
}
async function showTool(name){
  document.querySelectorAll('#tabs button').forEach(x=>x.classList.toggle('active', x.dataset.tool===name));
  if(!loadedTools[name]){
    if(toolCache[name]){ insertTool(name, toolCache[name]); delete toolCache[name]; }
    else{
      try{
        const r=await fetch('/tool/'+name+'?v=5.1');
        if(!r.ok) throw new Error('load failed');
        const html=await r.text();
        insertTool(name, html);
      }catch(e){ showToast('加载失败，请重试'); return; }
    }
  }
  document.querySelectorAll('.tool').forEach(x=>x.classList.remove('active'));
  document.getElementById('tool-'+name).classList.add('active');
}
document.getElementById('tabs').addEventListener('click', e=>{
  const b = e.target.closest('button[data-tool]'); if(!b) return;
  showTool(b.dataset.tool);
});
/* 悬停预取：鼠标移到页签上就提前拉，没等到点击才开始 */
document.getElementById('tabs').addEventListener('mouseover', e=>{
  const b = e.target.closest('button[data-tool]'); if(!b) return;
  if(!loadedTools[b.dataset.tool] && !toolCache[b.dataset.tool]) prefetchAll();
});
schedulePrefetch();

/* ---- JSON 树形查看器：默认左右、高亮、显示类型、显示角标 ---- */
let jsonOpts = {highlight:true, showType:true, showIndex:true, mode:'format'};
let lastParsed = null, lastPretty = '';
const DEMO_SIMPLE = '{"title": "json在线解析", "功能": ["JSON美化", "高亮显示"]}';
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function typeName(v){
  if(v===null) return 'null';
  if(Array.isArray(v)) return 'array';
  return typeof v;
}
function typeBadge(v){
  return jsonOpts.showType ? '<span class="jtype">'+typeName(v)+'</span>' : '';
}
function primHtml(v){
  if(v===null) return '<span class="jnull">null</span>';
  if(typeof v==='string') return '<span class="jstr">"'+esc(v)+'"</span>';
  if(typeof v==='number') return '<span class="jnum">'+v+'</span>';
  if(typeof v==='boolean') return '<span class="jbool">'+v+'</span>';
  return esc(String(v));
}
function isCollapsible(v){ return (typeof v==='object' && v!==null && (Array.isArray(v) ? v.length>0 : Object.keys(v).length>0)); }
function nodeHtml(keyHtml, v, comma){
  if(!isCollapsible(v)){
    return '<div>'+keyHtml+primHtml(v)+typeBadge(v)+comma+'</div>';
  }
  const isArr = Array.isArray(v);
  const open = isArr ? '[' : '{', close = isArr ? ']' : '}';
  const count = isArr ? v.length+' items' : Object.keys(v).length+' keys';
  let inner = '';
  if(isArr){
    v.forEach((item, i)=>{
      const k = jsonOpts.showIndex ? '<span class="jidx">['+i+']</span>: ' : '';
      inner += nodeHtml(k, item, i < v.length-1 ? ',' : '');
    });
  } else {
    const keys = Object.keys(v);
    keys.forEach((k, i)=>{
      const kh = '<span class="jkey">"'+esc(k)+'"</span>: ';
      inner += nodeHtml(kh, v[k], i < keys.length-1 ? ',' : '');
    });
  }
  return '<div><span class="jtoggle" onclick="toggleNode(this)">▾</span>'+keyHtml
    + '<span class="jbrace" onclick="toggleNode(this)">'+open+'</span>'
    + '<span class="jcount" onclick="toggleNode(this)"> '+count+' </span>'+typeBadge(v)
    + '<div class="jchildren">'+inner+'</div>'
    + '<div><span class="jbrace">'+close+'</span>'+comma+'</div></div>';
}
function toggleNode(el){
  const parent = el.parentElement;
  const kids = parent.querySelector(':scope > .jchildren');
  const tog = parent.querySelector(':scope > .jtoggle');
  const cnt = parent.querySelector(':scope > .jcount');
  if(!kids) return;
  const hidden = kids.classList.toggle('hidden');
  if(tog) tog.textContent = hidden ? '▸' : '▾';
  // 计数（2 keys / 2 items）始终保留，不改文本、不隐藏，折叠展开都可见
}
function expandAll(){
  document.querySelectorAll('#json-tree .jchildren.hidden').forEach(el=>el.classList.remove('hidden'));
  document.querySelectorAll('#json-tree .jtoggle').forEach(el=>el.textContent='▾');
}
function collapseAll(){
  document.querySelectorAll('#json-tree .jchildren').forEach(el=>el.classList.add('hidden'));
  document.querySelectorAll('#json-tree .jtoggle').forEach(el=>el.textContent='▸');
}
function renderJsonTree(){
  const out = document.getElementById('json-tree');
  const raw = val('json-in').trim();
  if(!raw){ out.innerHTML = '在左侧输入 JSON…'; lastParsed=null; return; }
  let obj;
  try{ obj = JSON.parse(raw); }
  catch(e){ out.innerHTML = '<div class="jerr">❌ JSON 解析失败：'+esc(e.message)+'</div>'; lastParsed=null; return; }
  lastParsed = obj;
  lastPretty = JSON.stringify(obj, null, 2);
  if(jsonOpts.mode==='compress'){
    const compact = JSON.stringify(obj);
    lastPretty = compact;
    out.innerHTML = '<div class="jplain">'+esc(compact)+'</div>';
    return;
  }
  if(!jsonOpts.highlight){
    out.innerHTML = '<div class="jplain">'+esc(lastPretty)+'</div>';
    return;
  }
  out.innerHTML = nodeHtml('', obj, '');
}
function toggleCompress(){
  const b = document.getElementById('btn-min');
  if(jsonOpts.mode==='format'){
    jsonOpts.mode='compress';
    b.textContent='JSON格式化'; b.classList.add('active');
  } else {
    jsonOpts.mode='format';
    b.textContent='JSON压缩'; b.classList.remove('active');
  }
  renderJsonTree();
}
function clearJson(){
  document.getElementById('json-in').value='';
  document.getElementById('json-tree').innerHTML='在左侧输入 JSON…';
  lastParsed=null; lastPretty='';
  showToast('已清空');
}
function copyJson(){
  if(!lastPretty){ showToast('先格式化出结果再复制'); return; }
  if(navigator.clipboard && navigator.clipboard.writeText){
    navigator.clipboard.writeText(lastPretty).then(()=>showToast('复制成功')).catch(()=>fallbackCopy());
  } else fallbackCopy();
}
function fallbackCopy(){
  const ta=document.createElement('textarea'); ta.value=lastPretty; document.body.appendChild(ta); ta.select();
  try{ document.execCommand('copy'); showToast('复制成功'); }catch(e){ showToast('复制失败，请手动选中复制'); }
  document.body.removeChild(ta);
}
let jsonTimer=null;
document.getElementById('json-in').addEventListener('input', ()=>{
  clearTimeout(jsonTimer);
  jsonTimer=setTimeout(()=>{ if(val('json-in').trim()) renderJsonTree(); }, 500);
});
/* Demo 默认简单示例，打开即格式化 */
document.getElementById('json-in').value = DEMO_SIMPLE;
renderJsonTree();
</script>
</body></html>"""

TOOL_FRAGMENTS = {
    'base64': r'''<div class="tool" id="tool-base64">
  <div class="jwrap">
    <div class="jleft">
      <label>输入文本</label><textarea id="b64-in"></textarea>
      <div class="radio"><label><input type="radio" name="b64-mode" value="encode" checked> 编码</label>
      <label><input type="radio" name="b64-mode" value="decode"> 解码</label></div>
      <button class="submit" onclick="callApi('base64',{text:val('b64-in'),mode:radio('b64-mode')},'b64-out')">转换</button>
    </div>
    <div class="jright"><div class="jright-head">结果输出</div><pre id="b64-out" class="jout">等你输入…</pre></div>
  </div>
</div>''',
    'hash': r'''<div class="tool" id="tool-hash">
  <div class="jwrap">
    <div class="jleft">
      <label>输入文本</label><input type="text" id="hash-in" placeholder="要算 hash 的文本">
      <button class="submit" onclick="callApi('hash',{text:val('hash-in')},'hash-out')">计算</button>
    </div>
    <div class="jright"><div class="jright-head">结果输出</div><pre id="hash-out" class="jout">等你输入…</pre></div>
  </div>
</div>''',
    'password': r'''<div class="tool" id="tool-password">
  <div class="jwrap">
    <div class="jleft">
      <label>长度（4-64）</label><input type="number" id="pw-len" value="16" min="4" max="64">
      <label><input type="checkbox" id="pw-sym" checked> 包含符号 !@#$%^&amp;*</label>
      <button class="submit" onclick="callApi('password',{length:val('pw-len'),symbols:document.getElementById('pw-sym').checked},'pw-out')">生成密码</button>
    </div>
    <div class="jright"><div class="jright-head">结果输出</div><pre id="pw-out" class="jout">点生成…</pre></div>
  </div>
</div>''',
    'text': r'''<div class="tool" id="tool-text">
  <div class="jwrap">
    <div class="jleft">
      <label>输入文本</label><textarea id="text-in"></textarea>
      <div class="radio"><label><input type="radio" name="text-mode" value="count" checked> 字数统计</label>
      <label><input type="radio" name="text-mode" value="upper"> 转大写</label>
      <label><input type="radio" name="text-mode" value="lower"> 转小写</label>
      <label><input type="radio" name="text-mode" value="reverse"> 反转</label></div>
      <button class="submit" onclick="callApi('text',{text:val('text-in'),mode:radio('text-mode')},'text-out')">处理</button>
    </div>
    <div class="jright"><div class="jright-head">结果输出</div><pre id="text-out" class="jout">等你输入…</pre></div>
  </div>
</div>''',
    'timestamp': r'''<div class="tool" id="tool-timestamp">
  <div class="jwrap">
    <div class="jleft">
      <p class="muted" id="now-line"></p>
      <label>时间戳 → 日期，填秒或毫秒；日期 → 时间戳，填 2026-11-25 15:00:00</label>
      <input type="text" id="ts-in" placeholder="1764050000 或 2026-11-25 15:00:00">
      <div class="radio"><label><input type="radio" name="ts-mode" value="to_date" checked> 时间戳 → 日期</label>
      <label><input type="radio" name="ts-mode" value="to_ts"> 日期 → 时间戳</label></div>
      <button class="submit" onclick="callApi('timestamp',{text:val('ts-in'),mode:radio('ts-mode')},'ts-out')">转换</button>
    </div>
    <div class="jright"><div class="jright-head">结果输出</div><pre id="ts-out" class="jout">等你输入…</pre></div>
  </div>
</div>''',
    'url': r'''<div class="tool" id="tool-url">
  <div class="jwrap">
    <div class="jleft">
      <label>输入文本 / URL</label><textarea id="url-in"></textarea>
      <div class="radio"><label><input type="radio" name="url-mode" value="encode" checked> 编码</label>
      <label><input type="radio" name="url-mode" value="decode"> 解码</label></div>
      <button class="submit" onclick="callApi('url',{text:val('url-in'),mode:radio('url-mode')},'url-out')">转换</button>
    </div>
    <div class="jright"><div class="jright-head">结果输出</div><pre id="url-out" class="jout">等你输入…</pre></div>
  </div>
</div>''',
    'uuid': r'''<div class="tool" id="tool-uuid">
  <div class="jwrap">
    <div class="jleft">
      <label>一次生成几个（1-50）</label><input type="number" id="uuid-n" value="5" min="1" max="50">
      <button class="submit" onclick="loadUuid()">生成 UUID</button>
    </div>
    <div class="jright"><div class="jright-head">结果输出</div><pre id="uuid-out" class="jout">点生成…</pre></div>
  </div>
</div>''',
}

@app.route("/tool/<name>")
def tool_fragment(name):
    frag = TOOL_FRAGMENTS.get(name)
    if frag is None:
        return jsonify({"ok": False, "error": "unknown tool"}), 404
    return frag, 200, {"Content-Type": "text/html; charset=utf-8"}

@app.route("/tool/all")
def tool_all():
    return jsonify({"ok": True, "version": APP_VERSION, "tools": TOOL_FRAGMENTS})

@app.after_request
def _optimize(resp):
    path = request.path
    if path.startswith("/tool/"):
        resp.headers["Cache-Control"] = "public, max-age=3600"
        try:
            body = resp.get_data()
            etag = hashlib.md5(body).hexdigest()
            resp.headers["ETag"] = etag
            if request.headers.get("If-None-Match") == etag:
                resp.status_code = 304
                resp.set_data(b"")
        except Exception:
            pass
    elif path in ("/", "/status"):
        resp.headers["Cache-Control"] = "no-cache"
    elif path.startswith("/api/") or path == "/deploy":
        resp.headers["Cache-Control"] = "no-store"
    # gzip：只压文本类、>200 字节的响应，Nodaroo 单文件、不用额外依赖
    try:
        if (resp.status_code == 200 and "gzip" in (request.headers.get("Accept-Encoding") or "")
                and resp.mimetype in ("text/html", "application/json")
                and not resp.headers.get("Content-Encoding")):
            body = resp.get_data()
            if len(body) > 200:
                resp.set_data(gzip.compress(body, compresslevel=6))
                resp.headers["Content-Encoding"] = "gzip"
                resp.headers["Vary"] = "Accept-Encoding"
                resp.headers["Content-Length"] = str(len(resp.get_data()))
    except Exception:
        pass
    return resp

@app.route("/")
def index():
    return INDEX_HTML

@app.route("/health")
def health():
    return jsonify({"status": "ok", "time": datetime.now(timezone.utc).isoformat()})

@app.route("/status")
def status():
    """状态页：版本、运行时长、工具列表。不含敏感信息，可公开访问。"""
    uptime = int(time.time() - START_TIME)
    hours, rem = divmod(uptime, 3600)
    minutes, seconds = divmod(rem, 60)
    uptime_str = f"{hours}小时{minutes}分{seconds}秒" if hours else f"{minutes}分{seconds}秒"
    tools = "".join(f"<li>{t}</li>" for t in
                    ["JSON 格式化", "时间戳", "Base64", "Hash", "UUID", "密码生成", "URL 编解码", "文本工具"])
    return (f"<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>状态 · Flask 工具箱</title>"
            f"<style>body{{font-family:system-ui,sans-serif;max-width:640px;margin:40px auto;"
            f"padding:0 16px;line-height:1.8;color:#222}}h1{{font-size:22px}}"
            f".ok{{color:#16a34a;font-weight:700}}ul{{padding-left:20px}}"
            f".muted{{color:#6b7280;font-size:13px}}</style></head><body>"
            f"<h1>🧰 Flask 工具箱</h1>"
            f"<p>状态：<span class=\"ok\">● 运行中</span> · 版本 v{APP_VERSION}</p>"
            f"<p>本次运行时长：{uptime_str}<br>启动时间（UTC）："
            f"{datetime.fromtimestamp(START_TIME, tz=timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}<br>"
            f"Python：{sys.version.split()[0]} · 主机：{os.uname().nodename}</p>"
            f"<p>工具（8 个）：</p><ul>{tools}</ul>"
            f"<p><a href=\"./\">← 回工具箱</a> · <a href=\"health\">/health</a></p>"
            f"<p class=\"muted\">Uppcoder Spark · 按需加载 + 批量预取 + waitress</p>"
            f"</body></html>")

def _deploy_async():
    """后台执行：git pull，有更新才重启。脱离当前进程跑，重启不影响本次响应。"""
    app_dir = os.path.dirname(os.path.abspath(__file__))
    restart_cmd = os.environ.get(
        "DEPLOY_RESTART_CMD",
        "supervisorctl -c /home/uppcoder/.config/supervisord.conf restart framework "
        "|| pkill -f 'app[.]py'",
    )
    script = (
        "sleep 2\n"
        f"cd {shlex.quote(app_dir)} || exit 1\n"
        "OUT=$(git pull --ff-only 2>&1) || "
        "{ echo \"$(date -Is) pull failed: $OUT\" >> deploy.log; exit 1; }\n"
        "echo \"$(date -Is) pull: $OUT\" >> deploy.log\n"
        "case \"$OUT\" in *\"Already up to date\"*) exit 0;; esac\n"
        f"{restart_cmd} >> deploy.log 2>&1\n"
    )
    try:
        subprocess.Popen(["sh", "-c", script], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        app.logger.warning("deploy spawn failed: %s", e)

@app.route("/deploy", methods=["POST"])
def deploy():
    """GitHub webhook：push 到 main 后自动更新。需配 GITHUB_WEBHOOK_SECRET 环境变量。
    注意：GitHub 必须能直接访问到本地址，Uppcoder 环境要切成 Public 才收得到。"""
    secret = os.environ.get("GITHUB_WEBHOOK_SECRET")
    if not secret:
        return jsonify({"ok": False, "error": "webhook 未配置"}), 503
    sig = request.headers.get("X-Hub-Signature-256", "")
    mac = hmac.new(secret.encode(), request.get_data(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest("sha256=" + mac, sig):
        return jsonify({"ok": False, "error": "签名不对"}), 401
    event = request.headers.get("X-GitHub-Event", "")
    if event == "ping":
        return jsonify({"ok": True, "msg": "pong"})
    if event != "push":
        return jsonify({"ok": True, "msg": f"忽略 {event}"})
    payload = request.get_json(silent=True) or {}
    if payload.get("ref") != "refs/heads/main":
        return jsonify({"ok": True, "msg": "不是 main 分支，忽略"})
    threading.Thread(target=_deploy_async, daemon=True).start()
    return jsonify({"ok": True, "msg": "已收到，开始更新"}), 202

@app.route("/api/now")
def api_now():
    return jsonify({"ok": True, "result": str(int(datetime.now(timezone.utc).timestamp()))})

def _data():
    return request.get_json(silent=True) or {}

@app.route("/api/json", methods=["POST"])
def api_json():
    try:
        obj = json.loads(_data().get("text", ""))
        pretty = json.dumps(obj, ensure_ascii=False, indent=2)
        compact = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        return jsonify({"ok": True, "result": f"✅ 合法 JSON\n\n--- 美化 ---\n{pretty}\n\n--- 压缩 ---\n{compact}"})
    except Exception as e:
        return jsonify({"ok": False, "error": f"不是合法 JSON：{e}"})

@app.route("/api/timestamp", methods=["POST"])
def api_timestamp():
    d = _data()
    raw = (d.get("text") or "").strip()
    try:
        if d.get("mode") == "to_ts":
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return jsonify({"ok": True, "result": f"Unix 秒：{int(dt.timestamp())}\nUnix 毫秒：{int(dt.timestamp()*1000)}"})
        ts = float(raw)
        if ts > 1e12:
            ts /= 1000
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        local = datetime.fromtimestamp(ts)
        return jsonify({"ok": True, "result": f"UTC：{dt.strftime('%Y-%m-%d %H:%M:%S')}\n本地：{local.strftime('%Y-%m-%d %H:%M:%S')}"})
    except Exception as e:
        return jsonify({"ok": False, "error": f"解析失败：{e}"})

@app.route("/api/base64", methods=["POST"])
def api_base64():
    d = _data()
    try:
        if d.get("mode") == "decode":
            out = base64.b64decode((d.get("text") or "").strip()).decode("utf-8")
        else:
            out = base64.b64encode((d.get("text") or "").encode("utf-8")).decode()
        return jsonify({"ok": True, "result": out})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})

@app.route("/api/hash", methods=["POST"])
def api_hash():
    b = (_data().get("text") or "").encode("utf-8")
    return jsonify({"ok": True, "result": f"MD5：{hashlib.md5(b).hexdigest()}\nSHA1：{hashlib.sha1(b).hexdigest()}\nSHA256：{hashlib.sha256(b).hexdigest()}"})

@app.route("/api/uuid")
def api_uuid():
    try:
        n = min(max(int(request.args.get("n", 5)), 1), 50)
    except ValueError:
        n = 5
    return jsonify({"ok": True, "result": "\n".join(str(uuid.uuid4()) for _ in range(n))})

@app.route("/api/password", methods=["POST"])
def api_password():
    d = _data()
    try:
        length = min(max(int(d.get("length") or 16), 4), 64)
    except ValueError:
        length = 16
    alphabet = string.ascii_letters + string.digits
    if d.get("symbols"):
        alphabet += "!@#$%^&*"
    return jsonify({"ok": True, "result": "".join(secrets.choice(alphabet) for _ in range(length))})

@app.route("/api/url", methods=["POST"])
def api_url():
    d = _data()
    try:
        out = urllib.parse.quote(d.get("text") or "", safe="") if d.get("mode") == "encode" else urllib.parse.unquote(d.get("text") or "")
        return jsonify({"ok": True, "result": out})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})

@app.route("/api/text", methods=["POST"])
def api_text():
    d = _data()
    raw = d.get("text") or ""
    mode = d.get("mode") or "count"
    if mode == "upper":
        out = raw.upper()
    elif mode == "lower":
        out = raw.lower()
    elif mode == "reverse":
        out = raw[::-1]
    else:
        out = (f"字符数：{len(raw)}\n去空格字符数：{len(raw.replace(' ', '').replace(chr(10), ''))}\n"
               f"行数：{len(raw.splitlines())}\n单词数：{len(raw.split())}")
    return jsonify({"ok": True, "result": out})

if __name__ == "__main__":
    port = int(os.environ.get("PORT") or os.environ.get("SERVER_PORT") or 8000)
    print(f"Flask 工具箱 v{APP_VERSION} running on http://0.0.0.0:{port}", flush=True)
    try:
        from waitress import serve
        # waitress 支持 keep-alive + 多线程，Flask 开发服务器每次请求都会关连接
        serve(app, host="0.0.0.0", port=port, threads=8)
    except ImportError:
        app.run(host="0.0.0.0", port=port, threaded=True)
