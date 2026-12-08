# MIT License
#
# Copyright (c) 2026 Vincentwei1021
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# 上の表示は MG Styles 15（https://github.com/Vincentwei1021/mg-styles-15、
# commit 3d7fcf7）の demos/09-bauhaus/film.js から、緩急の関数（io2・in2・prog・clamp）と
# 図形の考え方（扇形・半円・正方形の分割、網目の整数倍の移動、オーバーシュートなし）を
# 借りたため残している。
"""試行（2026-12-08、trial/mg-bauhaus-reel。main には入れない）：リールの型に Bauhaus の「図形の層」を重ねる。

今の型（templates/reel_1920.html をコピーして文面を入れた reel.html）は書きかえず、
その html を読んで図形の層（SVG、文字の下）を差しこんだ別の html を作る。書き出しは今の render_reel.py のまま。

  python3 templates/reel_bauhaus_layer.py build  <reel.html> <出力.html>   # 文面を入れ終えた reel.html で行う
  python3 templates/reel_bauhaus_layer.py check  <html> 2.9 6.6 ...   # 文字と図形の重なり・安全域を数える
  python3 templates/reel_bauhaus_layer.py stills <html> <出力フォルダ> 2.9 6.6 ...
  python3 templates/render_reel.py <出力.html> <出力.mp4>

決まり（CLAUDE.md の13、brand.css が正本。ユーロの前提 12/8 17:17、図形の位置の方針 12/8 17:26、置き場所の戻し 12/8 17:34）
- 色は brand.css の変数だけ（--es・--es2・--it・--it-stripe・--logo-l）。緑は細い線だけ
- 場面の時刻は reel.html の S をそのまま読む（型の 3.2／7.0／10.8／14.4 秒）。120 BPM には合わせず、場面の頭から 0.5 秒ごとに1動作
- 図形は網目 90px の上で動き、移動は網目の整数倍。字幕の右（x>900）と安全域の外には置かない
- 図形は文字の下に敷く。文字は足さない。写真・映像・音は使わない
- 図形は見出しと本文のあいだの空きに置く（最初の試作の形）。位置は決め打ちにせず、build のときに Playwright でページを開いて実際の文字位置から計算する：
  見出しの下端＝その場面の文字（.s の中。キッカー・帯・字幕は除く）が出そろったコマでの、いちばん下の下端
  本文ブロック＝字幕の箱 .cap（補足の文まで含む）。その場面にかかる字幕をすべて出して、上端のいちばん上と下端のいちばん下を読む
  範囲＝見出しの下端＋GAP 〜 本文の上端－GAP（GAP 45px、半網目）。図形は範囲の下端にそろえて置く（最初の試作も字幕の箱の上に下端をそろえていた）
  範囲の高さが図形の設計の高さに足りなければ、左（x 90）を軸に縮める。MIN_H（90px、1網目）未満なら、その場面は図形を出さない
  本文の下端は、図形が本文と重ならないことの確かめに使う（build で図形の帯と本文の帯が重なったら止める）
- 文面を変えたら build をやり直す（位置は build のときのページから取るため）
"""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

LAYER = r"""
<style>
#bh{position:absolute;left:0;top:0;width:1080px;height:1920px;pointer-events:none}
#bh .es{fill:var(--es)} #bh .es2{fill:var(--es2)} #bh .it{fill:var(--it)} #bh .its{fill:var(--it-stripe)} #bh .gold{fill:var(--logo-l)}
</style>
<svg id="bh" viewBox="0 0 1080 1920" xmlns="http://www.w3.org/2000/svg">
 <g id="bh1"><rect id="b1d" class="gold" x="493" y="870" width="4" height="0"/><circle id="b1c" class="es" cx="270" cy="1050" r="180"/><rect id="b1s" class="it" x="540" y="870" width="0" height="0"/></g>
 <g id="bh2"><path id="b2q" class="es"/><path id="b2t" class="es2"/></g>
 <g id="bh3"><rect id="b3l" class="it" x="540" y="1050" width="90" height="180"/><rect id="b3r" class="it" x="630" y="1050" width="90" height="180"/><path id="b3h" class="it"/><rect id="b3g" class="its" x="528" y="1230" width="6" height="0"/></g>
 <g id="bh4"><path id="b4l" class="es"/><path id="b4r" class="it"/></g>
</svg>
<script>
(()=>{
// 緩急（MG Styles 15 の film.js から。MIT）
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
const io2=u=>(u<0.5?2*u*u:1-Math.pow(-2*u+2,2)/2);   // power2.inOut、オーバーシュートなし
const in2=u=>u*u;                                      // 着地は止まるように
const prog=(t,t0,t1)=>clamp((t-t0)/(t1-t0));
const M=90, YB=1230;  // 網目 90px。図形はいったん下端 YB の設計の座標で描き、場面ごとの g の transform で置き場所に移す
const FIT=__FIT__;   // build のときにページから取った、場面ごとの置き場所（top：図形の上端、k：縮める率、show：出すか、need：設計の高さ。見出しと本文のあいだ）
const X0=90;         // 縮めるときの軸（左端）
const svg=document.getElementById('bh');
document.body.insertBefore(svg,document.body.firstChild);  // 文字の下に敷く（帯・キッカーより下）
const $=id=>document.getElementById(id);
const sector=(px,py,r,a0)=>{const a1=a0+Math.PI/2;return `M${px},${py}L${px+r*Math.cos(a0)},${py+r*Math.sin(a0)}A${r},${r} 0 0 1 ${px+r*Math.cos(a1)},${py+r*Math.sin(a1)}Z`};
const semi=(cx,cy,r,a0)=>{const a1=a0+Math.PI;return `M${cx+r*Math.cos(a0)},${cy+r*Math.sin(a0)}A${r},${r} 0 0 1 ${cx+r*Math.cos(a1)},${cy+r*Math.sin(a1)}Z`};
const tri=(x0,y1,w)=>`M${x0},${y1}L${x0+w},${y1}L${x0},${y1-w}Z`;
const DEG=Math.PI/180;
function bh(t){
  // 各場面の図形の濃さは、その場面の文字の濃さに合わせる（切りかえの時刻は型の S のまま）
  for(let i=1;i<=4;i++){const s=$('s'+i),f=FIT[i-1],g=$('bh'+i);
    g.style.opacity=(s&&f.show)?(s.style.opacity||0):0;
    // 設計の帯 [YB-need, YB] を [top, top+need*k] に移す
    g.setAttribute('transform',`translate(${X0},${f.top}) scale(${f.k}) translate(${-X0},${-(YB-f.need)})`);}
  // 場面1 表紙：左に赤い円、右に青い正方形、あいだに金の仕切り
  let a=S[0][0];
  $('b1d').setAttribute('height',360*io2(prog(t,a,a+0.5)));
  const u1=in2(prog(t,a+0.2,a+0.5)); $('b1c').setAttribute('cx',270-4*M*(1-u1)); $('b1c').style.opacity=t>=a+0.2?1:0;
  const s1=io2(prog(t,a+0.7,a+1.0))*360; $('b1s').setAttribute('width',s1);$('b1s').setAttribute('height',s1);$('b1s').setAttribute('y',YB-s1);
  // 場面2 スペイン：赤の四分円が角を軸に90°回る、黄の三角が1網目すべる
  a=S[1][0];
  $('b2q').setAttribute('d',sector(360,YB,270,(180+90*io2(prog(t,a+0.8,a+1.3)))*DEG));
  const k2=io2(prog(t,a+0.3,a+0.6));
  $('b2t').setAttribute('d',tri(720-M*io2(prog(t,a+1.8,a+2.3)),YB,180*k2));
  // 場面3 イタリア：青の正方形が2つに割れる、青の半円が1網目すべる、緑は細い線だけ
  a=S[2][0];
  const k3=io2(prog(t,a+0.3,a+0.6));
  $('b3l').setAttribute('height',180*k3);$('b3r').setAttribute('height',180*k3);
  $('b3l').setAttribute('y',YB-180*k3);$('b3r').setAttribute('y',YB-180*k3);
  $('b3r').setAttribute('x',630+M*io2(prog(t,a+0.8,a+1.3)));
  $('b3h').setAttribute('d',semi(360-M*io2(prog(t,a+1.8,a+2.3)),YB,135*io2(prog(t,a+0.5,a+0.8)),180*DEG));
  const g3=180*io2(prog(t,a+1.3,a+1.8)); $('b3g').setAttribute('height',g3);$('b3g').setAttribute('y',YB-g3);  // 緑は正方形の左の細い線（brand.css の .bar-it と同じ並び）
  // 場面4 まとめ：左の赤い半円と右の青い半円が中央で1つの円になり、また左右にほどける（ロゴの下に収めるため半径 90px）
  a=S[3][0];
  const k4=io2(prog(t,a+0.1,a+0.4));
  const m4=2*M*(io2(prog(t,a+0.6,a+1.2))-io2(prog(t,a+2.0,a+2.6)));
  $('b4l').setAttribute('d',semi(315+m4,YB-90,90*k4,90*DEG));
  $('b4r').setAttribute('d',semi(675-m4,YB-90,90*k4,-90*DEG));
}
const base=window.setFrame;
window.setFrame=f=>{base(f);bh(f/FPS);};
window.setFrame(0);
})();
</script>
"""

CHECK_JS = r"""t=>{
  setFrame(Math.round(t*30));
  const vis=el=>{let o=1;for(let e=el;e&&e!==document.body;e=e.parentElement){const s=getComputedStyle(e);o*=+s.opacity;if(s.display==='none')return 0}return o};
  const texts=[...document.querySelectorAll('.kicker,.over,.h,.who,.chips span,.src,.logo,.lab,.cap')].filter(e=>vis(e)>0.5&&e.textContent.trim());
  const shapes=[...document.querySelectorAll('#bh circle,#bh rect,#bh path')].filter(e=>vis(e)>0.05).map(e=>({id:e.id,r:e.getBoundingClientRect()})).filter(s=>s.r.width>1&&s.r.height>1);
  const ov=(a,b)=>a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom;
  const out=[];
  for(const e of texts){const r=e.getBoundingClientRect();
    const hits=shapes.filter(s=>ov(r,s.r)).map(s=>s.id);
    out.push({cls:e.className,text:e.textContent.trim().slice(0,16),top:Math.round(r.top),bottom:Math.round(r.bottom),right:Math.round(r.right),inSafe:r.top>=285&&r.bottom<=1635,hits});}
  return {t,texts:out,shapes:shapes.map(s=>({id:s.id,l:Math.round(s.r.left),t:Math.round(s.r.top),r:Math.round(s.r.right),b:Math.round(s.r.bottom),inSafe:s.r.top>=284.5&&s.r.bottom<=1635.5&&s.r.right<=900.5}))};
}"""


BODY = ".cap"            # 本文ブロック（補足の文まで含む）。この型では字幕の箱
GAP, MIN_H = 45, 90      # 見出しの下・本文の上の空き（半網目）、出す最低の高さ（1網目）
SAFE_TOP, SAFE_BOTTOM = 285, 285 + 1350
NEED = [360, 270, 180, 180]  # 場面1〜4の図形の設計の高さ（場面1：円と正方形 360、場面2：四分円 270、場面3：正方形 180、場面4：半円 180）

MEASURE_JS = r"""a=>{
  const [sel,FPS]=a; const out=[];
  const vis=el=>{let o=1;for(let e=el;e&&e!==document.body;e=e.parentElement)o*=+getComputedStyle(e).opacity;return o};
  for(let i=0;i<4;i++){
    const [s0,s1]=S[i];
    // 見出しの下端：場面の文字が出そろい、消え始める前（終わりの 0.3 秒前）のコマで、場面の中の文字のいちばん下
    setFrame(Math.round((s1-0.3)*FPS));
    let head=null;
    document.querySelectorAll('#s'+(i+1)+' *').forEach(e=>{
      if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()))return;
      if(vis(e)<0.5)return; const r=e.getBoundingClientRect(); head=Math.max(head??0,r.bottom);});
    // 本文ブロック：その場面にかかる字幕をすべて出して、上端のいちばん上と下端のいちばん下（出たあと 0.2 秒で濃くなるので、頭から 0.3 秒後で読む）
    let top=null,bottom=null;
    for(const [c0,c1,txt] of CAP){ if(!txt||c1<=s0||c0>=s1) continue;
      const t=Math.max(c0,s0)+Math.min(0.3,(Math.min(c1,s1)-Math.max(c0,s0))/2);
      setFrame(Math.round(t*FPS)); const r=document.querySelector(sel).getBoundingClientRect();
      top=Math.min(top??1e9,r.top); bottom=Math.max(bottom??0,r.bottom); }
    out.push({head,top,bottom});
  }
  setFrame(0); return out;
}"""


def fit(ms):
    res = []
    for m, need in zip(ms, NEED):
        head = round(m["head"] if m["head"] is not None else SAFE_TOP)
        btop = round(m["top"]) if m["top"] is not None else SAFE_BOTTOM + GAP   # 字幕の無い場面は安全域の下端まで
        bbot = round(m["bottom"]) if m["bottom"] is not None else SAFE_BOTTOM + GAP
        lo, hi = head + GAP, min(btop - GAP, SAFE_BOTTOM)
        avail = hi - lo
        show = avail >= MIN_H
        k = 1.0 if avail >= need else (round(avail / need, 4) if show else 0.0)
        h = need * k
        top = round(hi - h, 2)  # 範囲の下端にそろえる
        if show:  # 重ならないことの確かめ：図形の帯 [top, hi] が見出しの帯・本文の帯 [btop, bbot] にかからない
            assert top >= head and (hi <= btop or top >= bbot), ("図形が見出しか本文に重なる", head, btop, bbot, top, hi)
        res.append({"head": head, "bodyTop": btop, "bodyBottom": bbot, "lo": lo, "hi": hi, "top": top,
                    "avail": avail, "need": need, "k": k, "show": show})
    return res


def build(src, out):
    src = pathlib.Path(src); out = pathlib.Path(out)
    html = src.read_text()
    assert "window.setFrame=setFrame" in html and "const S=" in html, "今のリールの型（setFrame と S）ではない"
    with sync_playwright() as p:
        b, pg = _page(p, src)
        ms = pg.evaluate(MEASURE_JS, [BODY, 30])
        b.close()
    f = fit(ms)
    for i, x in enumerate(f, 1):
        print(f"場面{i}: 見出しの下端 y{x['head']}、本文の上端 y{x['bodyTop']}（下端 y{x['bodyBottom']}）→ 範囲 y{x['lo']}〜{x['hi']}、"
              f"あき {x['avail']}px／設計 {x['need']}px → "
              + (f"縮める率 {x['k']}、図形 y{x['top']}〜{x['hi']}" if x["show"] else "出さない（1網目未満）"))
    i = html.rindex("</body>")
    out.write_text(html[:i] + LAYER.replace("__FIT__", json.dumps(f)) + html[i:])
    print("ok", out)


def _page(p, html):
    html = pathlib.Path(html).resolve()
    tpl = pathlib.Path(__file__).resolve().parent
    import shutil
    if not (html.parent / "brand.css").exists(): shutil.copy(tpl / "brand.css", html.parent / "brand.css")
    if not (html.parent / "fonts").exists(): shutil.copytree(tpl / "fonts", html.parent / "fonts")
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    pg.goto(html.as_uri()); pg.wait_for_timeout(800)
    return b, pg


def check(html, times):
    bad = 0
    with sync_playwright() as p:
        b, pg = _page(p, html)
        for t in times:
            r = pg.evaluate(CHECK_JS, t)
            for x in r["texts"]:
                flag = ("重なり:" + ",".join(x["hits"]) if x["hits"] else "") + ("" if x["inSafe"] else " 安全域の外")
                bad += bool(flag.strip())
                print(f"{t:5.2f}s {x['cls'][:10]:10} {x['text']:16} y{x['top']}-{x['bottom']} 右{x['right']} {flag}")
            for x in r["shapes"]:
                if not x["inSafe"]:
                    bad += 1; print(f"{t:5.2f}s 図形 {x['id']} 安全域の外（または x>900）")
            print(f"{t:5.2f}s 図形: " + json.dumps(r["shapes"], ensure_ascii=False))
        b.close()
    print("問題", bad)
    return bad


def stills(html, outdir, times):
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b, pg = _page(p, html)
        for t in times:
            pg.evaluate("f=>setFrame(f)", round(t * 30))
            path = outdir / f"{pathlib.Path(html).stem}_{t:05.2f}s.png"
            pg.screenshot(path=str(path)); print(path)
        b.close()


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "build": build(a[1], a[2])
    elif len(a) >= 3 and a[0] == "check": sys.exit(1 if check(a[1], [float(x) for x in a[2:]]) else 0)
    elif len(a) >= 4 and a[0] == "stills": stills(a[1], a[2], [float(x) for x in a[3:]])
    else: print(__doc__); sys.exit(2)
