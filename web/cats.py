"""Build the local sticker set. Names and coat references: https://pcl-cats.github.io/cats/"""
from pathlib import Path
import json

cats = """布莱克黑 辣条橘 薯条橘 琥珀玳 库洛米玳 熊二橘 金豆金 咖啡彩 熊大橘 二宝狸 鲁智深牛 小捕快橘 白条白 橙C橘 层层橘 祺贵人虎 小喇叭金 汤圆虎 芝麻虎 小牛牛 稳稳三 白豆公白 乌萨奇狸 Happy牛 丧彪虎 花花玳 大脸橘 舒克金 lucky彩 唐小鸭金 金条橘 jojo狸 砂糖橘橘 云云彩 拿铁虎 毛毛斑 妹妹虎 肉松橘 仙贝斑 小保安雀 小豆子橘 雪饼金 奥利奥牛 江米团虎 贝塔金 黏豆包虎""".split()
coats = dict(黑="403e48",橘="f7b86a",玳="665053",彩="be9275",金="fff8eb",狸="fffaf1",牛="fffbf1",白="fffdf7",虎="b7a598",三="fffcf6",斑="ab8d75",雀="d1aa83")
out=Path(__file__).parent/"public"/"cats"
out.mkdir(exist_ok=True)
def path(d,fill="none",stroke="currentColor",width=2.6):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'
def oval(x,y,w,h,color,stroke="none"):
    return f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}" fill="{color}" stroke="{stroke}" stroke-width="2.5"/>'
def art(i,cat,prop):
    color=cat[-1]
    coat="#"+coats[color]
    ink="#443736"
    cream="#fff9ed"
    eye="#ffe399" if color in "黑玳" else "#392f31"
    mark="#cc793d" if color=="橘" else "#705747"
    head="M19 42Q16 26 21 12Q24 6 43 22Q55 18 69 22Q87 5 91 13Q96 25 93 42Q101 53 94 63L97 66L90 68Q81 79 56 79Q29 80 21 69L14 66L18 63Q10 56 19 42Z"
    a=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 112 104" color="{ink}" stroke-linejoin="round" stroke-linecap="round"><defs><clipPath id="fur"><path d="{head}"/></clipPath></defs>'
    a+=oval(56,96,44,4,"#47382c16")+path("M24 91Q25 60 56 61Q87 60 88 91Q72 99 24 91Z",coat)
    a+=f'<g transform="rotate({[0,-6,5,-3,4][i%5]} 56 61)">'+path(head,coat)
    a+='<g clip-path="url(#fur)">'
    if color in "金牛狸三":
        patch={"金":"#eea356","牛":"#47414a","狸":"#9c8979","三":"#edac64"}[color]
        a+=path("M10 9H54Q55 39 32 41Q10 50 10 58Z",patch,"none")
        if i%3 or color=="三":
            a+=path("M60 5H99V56Q94 43 77 42Q61 40 60 5Z","#46404a" if color=="三" else patch,"none")
    if color in "彩玳":
        a+=path("M12 20Q26 10 39 22T56 47Q47 56 35 41Q12 50 12 20M92 46Q66 48 73 75L97 72Z","#e89a53","none")
    if color in "橘虎斑彩雀狸":
        a+=path("M44 20L47 28M55 18V31M67 20L64 28M14 50L23 53M98 50L89 53M15 59L22 60M98 59L90 60","none",mark,4)
    if color in "斑虎橘雀" and i%2:
        a+=oval(56,73,23,15,"#ffe9cc")
    a+="</g>"+path(head)
    a+=path("M24 34L25 19L36 29M76 29L87 19L88 34","#f3a799","none")
    for j,x in enumerate((36,76)):
        if i%6 in (1,4) or (i%6==3 and j):
            a+=path(f"M{x-6} 51q6 {9 if i%6==4 else -10} 12 0","none",eye,3.3)
        else:
            a+=oval(x,50,4.6,6,eye)+oval(x-1,48,1.6,1.9,"white")
        a+=oval(x+(-6 if j==0 else 6),59,6,3,"#f5968b")
    a+=path("M7 52l13 3M5 62l14-2M92 55l13-3M93 60l14 3","none",ink,2)
    a+=oval(56,55,3.4,2.4,"#dc877a")
    if i%4==2:a+=path("M50 60Q56 77 62 60Z","#ff9a99")
    a+=path("M48 59q4 6 8-1q4 7 8 1","none",eye,2.2)+"</g>"
    accent=["#ffb896","#9acac1","#f0ce76","#b7b0db","#f19e9b","#9bbfdb"][i%6]
    if prop=="clock":
        a+=oval(56,80,20,20,accent,ink)+oval(56,80,15,15,cream)+path("M56 70V80L63 83")
    elif prop=="camera":
        a+=path("M28 68H44L48 62H64L68 68H84V96H28Z",accent)+oval(56,82,11,11,cream,ink)+oval(56,82,6,6,ink)+oval(54,80,2,2,"white")+oval(76,74,2,2,ink)
    elif prop=="book":
        a+=path("M56 74Q40 65 23 69V93Q40 91 56 99Q72 91 89 93V69Q72 65 56 74Z",accent)+path("M56 74V98M35 76L46 79M66 79L77 76","none",ink,2)
    elif prop=="flower":
        for x,y in [(56,73),(47,79),(50,90),(62,90),(65,79)]:a+=oval(x,y,7,7,accent)
        a+=oval(56,82,6,6,"#fff4af")
    elif prop=="heart":
        a+=path("M56 98Q19 76 40 68Q49 65 56 75Q65 62 76 70Q90 79 56 98Z","#f5a29e")
    elif prop=="fish":
        a+=path("M75 81Q48 56 30 81Q44 105 75 85L88 93V73Z",accent)+oval(42,79,2.5,2.5,ink)+path("M52 74Q58 81 52 89")
    elif prop=="cup":
        a+=oval(74,83,10,8,cream,ink)+path("M36 71H74Q74 96 63 96H47Q36 96 36 71Z",accent)+oval(55,73,17,3,"#915d46",ink)
    else:
        a+=path("M56 78Q25 59 35 90L56 84Q87 99 78 69Z",accent)+oval(56,81,6,6,accent,ink)
    for x in (27,85):
        a+=oval(x,85,10,9,coat,ink)+path(f"M{x-3} 92v-3m6 3v-3","none",ink,1.5)
    return a+"</svg>"

for i,cat in enumerate(cats):
    prop=["flower","fish","heart","cup","bow","book","clock","camera"][(i*3+i//6)%8]
    (out/f"{i}.svg").write_text(art(i,cat,prop))
for i,prop in enumerate(["clock","camera","book"]):
    (out/f"{prop}.svg").write_text(art([2,0,9][i],["橘","黑","三"][i],prop))
Path(__file__).with_name("catNames.ts").write_text("export const names="+json.dumps([c[:-1] for c in cats],ensure_ascii=False)+";"+chr(10),encoding="utf-8")
