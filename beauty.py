# -*- coding: utf-8 -*-
"""剪映工具箱 · 人物美颜预设模块

- 手工维护「人物名 - 美颜参数」预设（与剪映美颜面板参数一一对应）
- 从剪映草稿中自动导入能读取到的美颜预设（明文草稿；12.0 加密草稿会跳过并提示）
- 导出 TXT 清单与 SOP 文档（人物名-美颜参数）
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid

# ── 剪映 12.0 美颜面板参数定义（从剪映 Config/Modules/beauty_panels.ini 解析整理） ──
OVERALL_PRESETS = ["粉红芭比", "韩系清透", "蜜桃初妆", "冻龄幼态", "自然柔光", "轻氧真实", "少年光感"]

PARAM_GROUPS = [
    {"id": "skin", "name": "肤质", "params": [
        {"name": "磨皮", "min": 0, "max": 100},
        {"name": "美白", "min": 0, "max": 100},
        {"name": "匀肤", "min": 0, "max": 100},
        {"name": "丰盈", "min": 0, "max": 100},
        {"name": "祛斑祛痘", "min": 0, "max": 100},
        {"name": "祛法令纹", "min": 0, "max": 100},
        {"name": "祛黑眼圈", "min": 0, "max": 100},
        {"name": "亮眼", "min": 0, "max": 100},
        {"name": "白牙", "min": 0, "max": 100},
        {"name": "清晰", "min": 0, "max": 100},
    ]},
    {"id": "shape", "name": "脸型", "params": [
        {"name": "流畅脸", "min": 0, "max": 100},
        {"name": "小脸", "min": 0, "max": 100},
        {"name": "瘦脸", "min": 0, "max": 100},
        {"name": "窄脸", "min": -50, "max": 50},
        {"name": "V脸", "min": 0, "max": 100},
        {"name": "短脸", "min": 0, "max": 100},
        {"name": "下颌线", "min": 0, "max": 100},
        {"name": "下颌骨", "min": 0, "max": 100},
        {"name": "颧骨", "min": 0, "max": 100},
        {"name": "下巴长短", "min": -50, "max": 50},
        {"name": "下庭", "min": -50, "max": 50},
        {"name": "中庭", "min": -50, "max": 50},
        {"name": "上庭", "min": -50, "max": 50},
        {"name": "发际线", "min": -50, "max": 50},
    ]},
    {"id": "feature", "name": "五官", "params": [
        {"name": "大眼", "min": 0, "max": 100},
        {"name": "眼距", "min": -50, "max": 50},
        {"name": "开眼角", "min": 0, "max": 100},
        {"name": "眼高低", "min": -50, "max": 50},
        {"name": "眼倾斜", "min": -100, "max": 100},
        {"name": "鼻梁", "min": -50, "max": 50},
        {"name": "鼻高低", "min": -50, "max": 50},
        {"name": "鼻大小", "min": -50, "max": 50},
        {"name": "立体鼻", "min": 0, "max": 100},
        {"name": "小翘鼻", "min": 0, "max": 100},
        {"name": "驼峰鼻", "min": 0, "max": 100},
        {"name": "山根", "min": -50, "max": 50},
        {"name": "嘴大小", "min": -50, "max": 50},
        {"name": "嘴高低", "min": -50, "max": 50},
        {"name": "嘴倾斜", "min": -100, "max": 100},
        {"name": "微笑唇", "min": -50, "max": 50},
        {"name": "笑容", "min": -100, "max": 100},
        {"name": "眉高低", "min": -50, "max": 50},
        {"name": "眉间距", "min": -50, "max": 50},
        {"name": "眉峰", "min": -50, "max": 50},
        {"name": "眉倾斜", "min": -50, "max": 50},
    ]},
    {"id": "body", "name": "美体", "params": [
        {"name": "小头", "min": 0, "max": 100},
        {"name": "天鹅颈", "min": 0, "max": 100},
        {"name": "瘦手臂", "min": 0, "max": 100},
        {"name": "直角肩", "min": 0, "max": 100},
        {"name": "宽肩", "min": -50, "max": 50},
        {"name": "纤细", "min": 0, "max": 100},
        {"name": "匀称", "min": 0, "max": 100},
        {"name": "瘦身", "min": 0, "max": 100},
        {"name": "瘦腰", "min": 0, "max": 100},
        {"name": "瘦腿", "min": 0, "max": 100},
        {"name": "长腿", "min": 0, "max": 100},
        {"name": "丰胸", "min": -50, "max": 50},
        {"name": "美胯", "min": -50, "max": 50},
    ]},
]
GROUP_NAMES = [g["name"] for g in PARAM_GROUPS]

# 剪映美颜面板参数名 → (resource_id, third_resource_id)，用于把工具箱新增的参数写回剪映预设
_PANEL_RESOURCE = {
    "小脸": ("7406181120506678580", "7325345220688613914"),
    "瘦脸": ("7408078156944379136", "7126765507457323557"),
    "窄脸": ("7406181367068806415", "7358087267505672742"),
    "V脸": ("7406181003699440931", "7358087335411454501"),
    "下颌骨": ("7408077346814627107", "7126764917918536199"),
    "颧骨": ("7408076852092357903", "7127587811795931662"),
    "下巴长短": ("7408077033529527552", "7126765294038553096"),
    "短脸": ("7408076965246160163", "7126865570653278751"),
    "流畅脸": ("7408077026705280256", "7165761469231927838"),
    "下庭": ("7408077472211668276", "7130850220891443725"),
    "中庭": ("7408077414187797794", "7130850182488396325"),
    "上庭": ("7408077538024574243", "7130849819957924389"),
    "发际线": ("7408076610852654371", "7126865429154238984"),
    "大眼": ("7408077108586515746", "6998408219898941982"),
    "眼距": ("7408076875517480227", "7126765106901291550"),
    "开眼角": ("7408077213100166400", "7127587986190897677"),
    "眼高低": ("7408076872455654708", "7126763807031955981"),
    "眼倾斜": ("7406174970293849344", "7324285447469797897"),
    "立体鼻": ("7406179927055273250", "7327927399352373811"),
    "小翘鼻": ("7406180734387359010", "7327927525269574154"),
    "驼峰鼻": ("7406018149583310114", "7327960968229556772"),
    "瘦鼻": ("7408076752733359360", "6998408142216237575"),
    "鼻梁": ("7408077224018005263", "7130850589667234341"),
    "鼻高低": ("7408077050600262946", "7130850677701480991"),
    "山根": ("7408077310651354402", "7130850559287890468"),
    "鼻大小": ("7408077058544323874", "7131937322504819207"),
    "嘴大小": ("7408077448513998114", "7126865288603111949"),
    "嘴高低": ("7408076336658500864", "7126865706863301133"),
    "笑容": ("7406174614939880704", "7324655031494382106"),
    "微笑唇": ("7408077321175026944", "7130850252298392072"),
    "嘴倾斜": ("7406181636397616419", "7324263023328104997"),
    "流畅眉": ("7406174746829737231", "7324888501323829786"),
    "柳叶眉": ("7406174757474848034", "7324681518893240870"),
    "剑眉": ("7406181304087121192", "7324887465041334835"),
    "眉间距": ("7408076851651874088", "7130850519416836645"),
    "眉高低": ("7408076646399446306", "7130850328877994509"),
    "眉峰": ("7408076485501701428", "7130850435321041444"),
    "眉倾斜": ("7408077098339929384", "7130850469085188645"),
    "匀肤": ("7408077497142693135", "7106322605304451614"),
    "丰盈": ("7408076532146605312", "7165761391037518350"),
    "祛斑祛痘": ("7442228961163088434", "7442228961163088434"),
    "磨皮": ("7408076339699322112", "6976822940608238093"),
    "祛法令纹": ("7408077446257331471", "7127560078508429831"),
    "亮眼": ("7407779333319724340", "7210363411970921017"),
    "祛黑眼圈": ("7408077132145937679", "7127559798861599268"),
    "美白": ("7408076966164778255", "6998408303826965006"),
    "白牙": ("7408077691880049960", "6998408263892996639"),
    "小头": ("7408076932065152296", "6976812039847023111"),
    "天鹅颈": ("7406180893372550415", "7187453444146336313"),
    "瘦手臂": ("7406181270591524148", "7187394795965256247"),
    "直角肩": ("7406017976282942754", "7246635041663488567"),
    "宽肩": ("7406181056145050914", "7236602593852527141"),
    "纤细": ("7675620818189077810", "0"),
    "匀称": ("7675620798056484123", "0"),
    "瘦身": ("7408076848183250216", "6976812219048661540"),
    "瘦腰": ("7408076901228629300", "6976812120591569416"),
    "瘦腿": ("7646267735386656027", "0"),
    "长腿": ("7408076581794499875", "6956089104412971534"),
    "丰胸": ("7406181069654887695", "7168288902728389157"),
    "美胯": ("7406174942535929128", "7168289037562679838"),
    "拉长": ("7406180541361392896", "7002806881164988942"),
    "瘦身瘦腿": ("7406017234474175796", "7002806924408263205"),
    "放大缩小": ("7406174489727339791", "7002806826005697061"),
    "粉红芭比": ("7641495580497169706", "0"),
    "韩系清透": ("7594398775116893446", "0"),
    "蜜桃初妆": ("7594398229333019967", "0"),
    "冻龄幼态": ("7598113292887854346", "0"),
    "自然柔光": ("7594400577153453348", "0"),
    "轻氧真实": ("7594401455352597823", "0"),
    "少年光感": ("7594401058609171731", "0"),
    "美黑": ("7408757645705743616", "7148619720189547044"),
    "粉白": ("7408757645705760000", "7148721123838923295"),
    "冷白": ("7408757645705776384", "7148720872105185800"),
    "暖白": ("7408757645705792768", "7148720647714116132"),
    "小麦色": ("7408757645705809152", "7148720006614749732"),
    "下颌线": ("7493863675460160807", "0"),
    "白开水": ("7406181272059596066", "7268611445313507877"),
    "淡盐系": ("7406173825450233122", "7269610648722477625"),
    "原生": ("7406180567638740258", "7348351091118969359"),
    "甜心芭比": ("7406173953661701411", "7263035065511187005"),
    "雀斑自由": ("7408077178895682831", "7154258998319911437"),
    "芋泥啵啵": ("7408078020835118376", "7154258998328300046"),
    "小魔女": ("7406181364103449871", "7271129993399243301"),
    "韩系蜜桃": ("7406180936083164431", "7241118265613750840"),
    "拜年妆": ("7406181031520259343", "7189193298639065656"),
    "柿柿如意": ("7406174795131260194", "7189193034200781372"),
    "奶杏": ("7406180241716071695", "7235938046191866424"),
    "纯欲蝴蝶兰": ("7406173928936279336", "7327202399372710452"),
    "夏日清透感": ("7406174064206826767", "7267081203486822967"),
    "doll感": ("7406181641258798388", "7204746549035799077"),
    "人形电脑": ("7406180028360281378", "7202169404975485499"),
    "猫系女友": ("7406174674402495759", "7267827717184164410"),
    "微醺": ("7406173954416692532", "7271129627353944633"),
    "新年开运妆": ("7406181359015808256", "7327205752056058408"),
    "中国妆": ("7406181185690357027", "7187309936395686461"),
    "腮红大法": ("7406180976516205864", "7226666779211207227"),
    "热红酒": ("7406180529718037800", "7311677923121959475"),
    "夏日白开水": ("7406180115371101475", "7244820474687918653"),
    "冬日白开水": ("7406174256108719375", "7187309936395686437"),
    "初恋": ("7406180958421945640", "7154258998324105736"),
    "英气": ("7406181378557070627", "7202860622369788471"),
    "春日樱花妆": ("7406174577568517411", "7366167621227516435"),
    "派对微醺": ("7406174206645325056", "7309724478756360714"),
    "90年代": ("7406175181615402280", "7324657002670461450"),
    "学姐妆": ("7406181235665456436", "7154258998319911438"),
    "心动": ("7406174469707926819", "7196978269260878373"),
    "无花果": ("7406181156770565428", "7322328321969099302"),
    "盐系": ("7406180789513129250", "7273756165836640823"),
    "甜系白开水": ("7406181224902888738", "7273756259902296637"),
    "白鹿好运妆": ("7406174013644426531", "7181374519079080505"),
    "韩国学妹": ("7408077033378532608", "7154258998324105764"),
    "上镜韩妹": ("7406174048629165364", "7210671424225153596"),
    "淡人妆": ("7406181345992379688", "7376172391774294554"),
    "清透感": ("7406181505413713187", "7248523280791900728"),
    "落日": ("7406181589526367522", "7154258998319911431"),
    "冷感": ("7406181227415342336", "7235931216854127160"),
    "夏日桃桃": ("7406180455961136436", "7268611177469448761"),
    "美拉德妆": ("7406180661783989539", "7272245910145339963"),
    "古早韩妆": ("7406181453064572212", "7304997392086995465"),
    "男友": ("7406180678133386548", "7200284113964634682"),
    "兔兔妆": ("7406179674688163112", "7187309936395686456"),
    "橘子汽水": ("7406016931926379816", "7391781771496395301"),
    "郁金香": ("7406180345395105064", "7231490688204935737"),
    "芭蕾少女": ("7406180604204698895", "7223303126919418405"),
    "小烟熏": ("7408077199015726351", "7154258998324122120"),
    "男生": ("7406180859033750824", "7154258998319911460"),
    "减龄妆": ("7406181043188796712", "7207729715845534263"),
    "淡妆公式": ("7406174852874341684", "7296469047846113802"),
    "元气": ("7406181648317844771", "7271130195149460023"),
    "裸妆": ("7406181596337949967", "7154258998315717157"),
    "氧气感": ("7406174119940721935", "7154258998315717150"),
    "草莓冰茶": ("7408077568752045347", "7155434806879195678"),
    "初美": ("7406181066823732515", "7287873907887968823"),
    "杏仁烤奶": ("7406181764923657507", "7297145391651230234"),
    "红宝石": ("7408077553891609896", "7155434806883389966"),
    "费洛蒙": ("7407779701294452020", "7293083662801703475"),
    "珊瑚裸粉": ("7406181389613190435", "7312349750232093194"),
    "烟粉": ("7406180518250712355", "7297145535822041626"),
    "元气甜柚": ("7406174351718010146", "7392963749981721115"),
    "柔和粉": ("7408076694126365992", "7155434806875017736"),
    "冰萃美式": ("7406180633006968064", "7312349616400241189"),
    "自然裸色": ("7408076994463780111", "7155434806875001352"),
    "魔女紫": ("7407778857819983104", "7293083962115625498"),
    "电光蓝": ("7407780118225030440", "7293062210576716298"),
    "南瓜糖": ("7407779576430038312", "7293083806720856627"),
    "脏南瓜": ("7408076250339740980", "7155434806875001380"),
    "美杜莎": ("7407780451747646772", "7293084077060526618"),
    "燕麦奶茶": ("7406180832710266147", "7294519980849107466"),
    "枪林蔷薇": ("7406180485614865716", "7379203795969905178"),
    "杏子": ("7406180665495964962", "7314954828189274661"),
    "亮橘": ("7406181066823765263", "7294520237959942666"),
    "荧光粉": ("7406180719233387811", "7294520110348243494"),
    "野莓粉": ("7406174410027175220", "7379174169038033447"),
    "春日橘": ("7406181476619832576", "7379203254200046118"),
    "橡皮粉": ("7406180724149079330", "7314954989728698931"),
    "薰衣草": ("7406180402202823988", "7294519898330370569"),
    "冰透芭乐": ("7406181385926446371", "7379168218381816331"),
    "婴儿粉": ("7406180986888654120", "7294520332327588389"),
    "粉桃": ("7406174928266906932", "7294519805711749669"),
    "小V脸": ("7406180342048115968", "7314955296311349787"),
    "精致": ("7406174564343991586", "7299816054958592521"),
    "盒鼻": ("7406174451949260084", "7314955388783170074"),
    "立体": ("7406179915206348032", "7299816321552749082"),
    "混血": ("7406181489412427060", "7299815911169462835"),
    "直鼻": ("7406180845658066228", "7299815812435546651"),
    "韩系": ("7406174767792901416", "7379236260155494949"),
    "自然": ("7406181235799674127", "7299816724596003355"),
    "苹果肌": ("7406174968096001332", "7299816431275741706"),
    "饱满": ("7406180908216175887", "7314955525265822258"),
    "娃娃": ("7406174836470435107", "7301918465223299594"),
    "妈生": ("7406181438145580288", "7301918190378947122"),
    "校花": ("7406174769218997544", "7301918643560911411"),
    "桃花": ("7406173948041252131", "7301918274923532838"),
    "甜丧": ("7406180529726344463", "7301918376119505417"),
    "野生眉": ("7406181254669929763", "7327161067849650703"),
    "绒绒眉": ("7406174643247123746", "7327160972320182819"),
    "标准眉": ("7406180431730707727", "7327161323752526376"),
    "侠客眉": ("7406174539454909730", "7327161462424605184"),
    "古韵眉": ("7406175039264951592", "7327161156982804992"),
    "淡颜眉": ("7406174445548719394", "7327161248552849955"),
    "洋娃娃": ("7406180523250289972", "7366118614992163368"),
    "妈生感": ("7408077756392672546", "7156077013508297252"),
    "小猫卷翘": ("7406174432668028175", "7293792273211331082"),
    "野生": ("7408076560076442914", "7156077640523190792"),
    "欧美": ("7408077660934491427", "7156077379343880741"),
    "娃娃睫": ("7406181070514720040", "7312075211547873819"),
    "妈生感II": ("7406175199361649920", "7312075031700312626"),
    "网感": ("7408077323980836111", "7154325877147324965"),
    "太阳花": ("7406179901545483554", "7392963489783878170"),
    "仙子毛": ("7408077315642576128", "7154325877143114248"),
    "小野猫": ("7406174561663782159", "7327169824285528616"),
    "妩媚": ("7406180977199942947", "7327169502469165583"),
    "俏皮": ("7406179874521632035", "7327169578012774964"),
    "侠客": ("7406174026269199668", "7327169399524168207"),
    "厌世": ("7406174933820198196", "7327169244779516456"),
    "奶油粉棕": ("7408077575353814306", "7154325878229438984"),
    "低饱和灰": ("7408077018560073000", "7154325878166524424"),
    "轮廓增强": ("7406181317001366824", "7295607814167204378"),
    "日常橘": ("7408076708705799464", "7157920993934053901"),
    "烟熏": ("7408076899777350927", "7154325878283964965"),
    "氛围感": ("7406174590969449780", "7287860777967424056"),
    "大地棕": ("7408078015114054952", "7156068081670820382"),
    "少女粉": ("7408077631049960744", "7156067815114412581"),
    "欣欣子": ("7406174382676086050", "7338026162548904482"),
    "海雾蓝": ("7406179526570560783", "7338026531647656483"),
    "水光黑": ("7406180417797229859", "7338026257273066018"),
    "猕猴桃": ("7406174828278877475", "7338026351632323072"),
    "水润": ("7406173887018323234", "7156089402546983431"),
    "美式甜心": ("7406175318072888576", "7158095390271607304"),
    "高鼻梁": ("7406180402349624628", "7156089175639331358"),
    "纯欲": ("7406175201282592040", "7338038362697110016"),
    "妈生雀斑": ("7406180858115263744", "7338038432997839375"),
    "幼态": ("7406180715752213760", "7338038698736357922"),
    "晒伤": ("7406174488410262784", "7338038522835636736"),
    "泪痣": ("7406181380121529634", "7338038618394464803"),
    "makeup-root": ("7406180793103420724", "7273096354098844221"),
    "清晰": ("7598460431144963366", "0"),
}


# ───────────────────────── 预设存储 ─────────────────────────

def _new_id() -> str:
    return "b_" + uuid.uuid4().hex[:12]


def load_presets(path: str) -> list[dict]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        presets = data.get("presets") if isinstance(data, dict) else data
        if isinstance(presets, list):
            return [p for p in presets if isinstance(p, dict)]
    except Exception:
        pass
    return []


def save_presets(path: str, presets: list[dict]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"presets": presets}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _clean_preset(raw: dict, existing: dict | None = None) -> dict:
    """规范化前端提交的预设数据。"""
    p = dict(existing or {})
    p["person"] = str(raw.get("person") or p.get("person") or "").strip()[:60] or "未命名人物"
    p["name"] = str(raw.get("name") or p.get("name") or "").strip()[:80]
    overall = str(raw.get("overall") or "").strip()
    p["overall"] = overall if overall in OVERALL_PRESETS else ""
    try:
        p["overallIntensity"] = max(0, min(100, int(round(float(raw.get("overallIntensity", 60))))))
    except Exception:
        p["overallIntensity"] = 60
    params = raw.get("params") or {}
    clean_params: dict[str, float] = {}
    if isinstance(params, dict):
        for k, v in params.items():
            if not isinstance(k, str) or "|" not in k:
                continue
            try:
                val = float(v)
            except Exception:
                continue
            if abs(val) > 0.0001:
                iv = int(round(val))
                clean_params[k] = iv if abs(val - iv) < 0.01 else round(val, 1)
    p["params"] = clean_params
    p["note"] = str(raw.get("note") or p.get("note") or "").strip()[:2000]
    p["source"] = p.get("source") or "manual"
    p.setdefault("id", _new_id())
    p["updated"] = time.time()
    return p


def save_preset(path: str, raw: dict) -> dict:
    presets = load_presets(path)
    pid = str(raw.get("id") or "").strip()
    existing = next((p for p in presets if p.get("id") == pid), None) if pid else None
    cleaned = _clean_preset(raw, existing)
    if existing is not None:
        existing.update(cleaned)
    else:
        presets.append(cleaned)
    save_presets(path, presets)
    return cleaned


def delete_presets(path: str, ids: list[str]) -> int:
    idset = set(ids)
    presets = load_presets(path)
    kept = [p for p in presets if p.get("id") not in idset]
    n = len(presets) - len(kept)
    if n:
        save_presets(path, kept)
    return n


# ───────────────────────── 草稿导入（仅明文可读草稿） ─────────────────────────

def guess_person(draft_name: str) -> str:
    """从草稿名猜人物名：'1222 Rocky的梦想车库-BJ30' -> 'Rocky的梦想车库'，'261016沈畅新号-口播07' -> '沈畅'。"""
    s = (draft_name or "").strip()
    t = re.sub(r"^\d{1,4}[\.\-]\d{1,2}[\s\-]+", "", s)   # 去掉 "9.25 " 这类日期
    t = re.sub(r"^\d{1,4}\s+", "", t)                    # 去掉 "1222 " 这类日期
    t = re.sub(r"^\d{4,8}", "", t)                       # 去掉 "261016" 紧贴的日期
    t = re.split(r"\s*[-–—_]\s*", t)[0]                  # 取 "-" 前部分
    t = re.sub(r"\s*口播\s*\d*\s*$", "", t)               # 去掉 " 口播11"
    t = re.sub(r"新号$", "", t).strip()
    return t or s or draft_name


def find_draft_roots(data_dir: str) -> list[str]:
    """定位剪映草稿所在目录（草稿文件夹的父目录）。"""
    roots: list[str] = []

    def add(p):
        if not p:
            return
        p = os.path.normpath(p)
        if os.path.isdir(p) and p.lower() not in [r.lower() for r in roots]:
            roots.append(p)

    # 1. 草稿位置映射（用户把草稿放到了 D 盘等自定义位置）
    try:
        mp = os.path.join(data_dir, "Config", "LocalDraftFolder", "draft_folder_mappings.json")
        with open(mp, "r", encoding="utf-8") as f:
            maps = json.load(f)
        for m in maps.get("mappings", []) or []:
            dp = str(m.get("draftPath") or "")
            if dp:
                add(os.path.dirname(os.path.normpath(dp)))
    except Exception:
        pass
    # 2. 全局设置中的自定义草稿目录
    try:
        gs = os.path.join(data_dir, "Config", "globalSetting")
        txt = open(gs, "r", encoding="utf-8", errors="ignore").read()
        m = re.search(r"currentCustomDraftPath\s*=\s*(.+)", txt)
        if m:
            add(m.group(1).strip().replace("\\\\", "\\"))
    except Exception:
        pass
    # 3. 默认草稿目录
    lad = os.environ.get("LOCALAPPDATA", "")
    if lad:
        add(os.path.join(lad, "JianyingPro", "User Data", "Projects", "com.lveditor.draft"))
    return roots


def _iter_plain_json(ddir: str):
    """列出草稿内明文的模板/草稿 JSON（加密文件以 base64 开头，跳过）。"""
    cands = [os.path.join(ddir, "template.json"), os.path.join(ddir, "draft_content.json")]
    tl = os.path.join(ddir, "Timelines")
    if os.path.isdir(tl):
        try:
            for sub in os.listdir(tl):
                sp = os.path.join(tl, sub)
                if os.path.isdir(sp):
                    cands.append(os.path.join(sp, "template.json"))
                    cands.append(os.path.join(sp, "draft_content.json"))
        except OSError:
            pass
    for p in cands:
        if os.path.isfile(p):
            try:
                if os.path.getsize(p) > 200 * 1024 * 1024:
                    continue
                with open(p, "rb") as f:
                    if f.read(1) == b"{":
                        yield p
            except OSError:
                continue


def _extract_from_doc(doc: dict) -> list[dict]:
    """从明文草稿 JSON 里提取美颜预设信息。"""
    out: list[dict] = []
    seen = set()
    mats = doc.get("materials") or {}
    for v in mats.get("videos") or []:
        if not isinstance(v, dict):
            continue
        for info in (v.get("beauty_face_preset_infos") or []):
            if not isinstance(info, dict):
                continue
            pid = str(info.get("preset_id") or "").strip()
            if not pid:
                continue
            rm = info.get("rate_map") or ""
            inten = 100
            try:
                rmj = json.loads(rm) if isinstance(rm, str) and rm.strip() else (rm if isinstance(rm, dict) else {})
                if isinstance(rmj, dict) and rmj.get("intensity") is not None:
                    inten = int(round(float(rmj.get("intensity"))))
            except Exception:
                pass
            key = (pid, inten)
            if key in seen:
                continue
            seen.add(key)
            out.append({"preset_id": pid, "intensity": inten, "auto": False})
        ap = v.get("beauty_face_auto_preset") or {}
        if isinstance(ap, dict) and ap.get("preset_id"):
            key = ("auto", ap.get("preset_id"), str(ap.get("name") or ""))
            if key not in seen:
                seen.add(key)
                out.append({"preset_id": str(ap.get("preset_id")), "intensity": 100,
                            "name": str(ap.get("name") or ""), "auto": True})
    return out


def scan_drafts(data_dir: str) -> list[dict]:
    """扫描所有剪映草稿，返回可读取的美颜预设列表。"""
    drafts = []
    visited = set()
    for root in find_draft_roots(data_dir):
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for nm in names:
            if nm.startswith("."):
                continue
            ddir = os.path.join(root, nm)
            if not os.path.isdir(ddir):
                continue
            if not any(os.path.exists(os.path.join(ddir, x)) for x in ("draft_content.json", "draft.extra", "Timelines")):
                continue
            key = os.path.normcase(ddir)
            if key in visited:
                continue
            visited.add(key)
            presets: list[dict] = []
            seen = set()
            for pf in _iter_plain_json(ddir):
                try:
                    with open(pf, "r", encoding="utf-8", errors="ignore") as f:
                        doc = json.load(f)
                except Exception:
                    continue
                for item in _extract_from_doc(doc):
                    k = (item.get("preset_id"), item.get("intensity"), item.get("name"))
                    if k in seen:
                        continue
                    seen.add(k)
                    presets.append(item)
            encrypted = False
            dc = os.path.join(ddir, "draft_content.json")
            if os.path.isfile(dc):
                try:
                    with open(dc, "rb") as f:
                        encrypted = f.read(1) != b"{"
                except OSError:
                    pass
            has_plain = bool(list(_iter_plain_json(ddir)))
            drafts.append({
                "name": nm,
                "path": ddir,
                "encrypted": encrypted and not has_plain,
                "hasPlain": has_plain,
                "presets": presets,
            })
    return drafts


def import_drafts(data_dir: str, presets_path: str) -> dict:
    """从可读草稿导入美颜预设，返回导入结果。"""
    existing = load_presets(presets_path)
    drafts = scan_drafts(data_dir)
    have_draft_names = {p.get("draft") for p in existing if p.get("source") == "draft" and p.get("draft")}
    imported: list[dict] = []
    skipped: list[dict] = []
    for d in drafts:
        if not d["presets"]:
            if d["encrypted"]:
                skipped.append({"name": d["name"], "reason": "草稿已加密（剪映 12.0），无法读取"})
            continue
        if d["name"] in have_draft_names:
            skipped.append({"name": d["name"], "reason": "已导入过"})
            continue
        person = guess_person(d["name"])
        for idx, item in enumerate(d["presets"]):
            overall_name = item.get("name") or ""
            note_bits = []
            if not overall_name:
                note_bits.append(f"整体预设 ID：{item['preset_id']}（草稿导入，可在剪映里核对预设名称后改「整体预设」）")
            entry = {
                "id": _new_id(),
                "person": person,
                "name": d["name"] + (f" #{idx + 1}" if len(d["presets"]) > 1 else ""),
                "overall": overall_name if overall_name in OVERALL_PRESETS else "",
                "overallIntensity": int(item.get("intensity") or 100),
                "params": {},
                "note": "；".join(note_bits),
                "source": "draft",
                "draft": d["name"],
                "updated": time.time(),
            }
            existing.append(entry)
            imported.append(entry)
    if imported:
        save_presets(presets_path, existing)
    return {
        "ok": True,
        "imported": len(imported),
        "presets": imported,
        "skipped": skipped,
        "draftTotal": len(drafts),
        "draftReadable": sum(1 for d in drafts if d["presets"]),
    }


# ───────────────────────── 剪映「美颜预设」目录导入（BeautyFace） ─────────────────────────

# 预设 JSON 中 makeup 的 adjust_params 名称 → 中文显示
_ADJUST_LABEL = {
    "face_adjust_stereo_ziran": "立体修容·自然",
    "face_adjust_stereo_liti": "立体修容·立体",
    "face_adjust_stereo_baoman": "立体修容·饱满",
    "face_adjust_stereo_zhibi": "立体修容·直鼻",
    "face_adjust_stereo_pingguoji": "立体修容·苹果肌",
    "face_adjust_stereo_jingzhi": "立体修容·精致",
    "face_adjust_stereo_hebi": "立体修容·盒鼻",
    "face_adjust_stereo_hanshi": "立体修容·韩系",
    "face_adjust_stereo_fajixian": "立体修容·混血",
    "face_adjust_stereo_xiaovlian": "立体修容·小V脸",
}

# 参数名 → 所属分组（用于把剪映预设里的参数归到面板分组）
_NAME_TO_GROUP = {}
for _g in PARAM_GROUPS:
    for _p in _g["params"]:
        _NAME_TO_GROUP.setdefault(_p["name"], _g["name"])


def _fixed_drives_() -> list[str]:
    drives = []
    try:
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i in range(26):
            if mask & (1 << i):
                root = f"{chr(65 + i)}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(root) == 3:  # 固定磁盘
                    drives.append(root)
    except Exception:
        drives = ["C:\\", "D:\\", "E:\\"]
    return drives


def read_custom_preset_path(data_dir: str) -> str:
    """从剪映配置 globalSetting 读取「预设保存位置」(customPresetPath)。"""
    try:
        gs = os.path.join(data_dir, "Config", "globalSetting")
        with open(gs, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        m = re.search(r"customPresetPath\s*=\s*(.+)", txt)
        if m:
            return m.group(1).strip().replace("\\\\", "\\")
    except Exception:
        pass
    return ""


def find_preset_dirs(data_dir: str) -> list[str]:
    """定位剪映「美颜预设」目录（其下应有 BeautyFace 子目录）。"""
    cands: list[str] = []

    def add(p):
        if not p:
            return
        try:
            p = os.path.normpath(p)
        except Exception:
            return
        if p.lower() in [c.lower() for c in cands]:
            return
        if os.path.isdir(os.path.join(p, "BeautyFace")) or os.path.isdir(p):
            cands.append(p)

    # 1. 剪映设置里的自定义预设保存位置（有效时优先只用它）
    cp = read_custom_preset_path(data_dir)
    if cp:
        cp_norm = os.path.normpath(cp)
        if os.path.isdir(os.path.join(cp_norm, "BeautyFace")):
            return [cp_norm]
        add(cp_norm)
    # 2. 与草稿根目录同级的 JianyingPro Presets
    for r in find_draft_roots(data_dir):
        add(os.path.join(os.path.dirname(os.path.normpath(r)), "JianyingPro Presets"))
    # 3. 各磁盘常见位置（浅层扫描）
    for drv in _fixed_drives_():
        add(os.path.join(drv, "JianyingPro Presets"))
        add(os.path.join(drv, "剪映工程", "JianyingPro Presets"))
        try:
            level1 = os.listdir(drv)
        except OSError:
            continue
        for nm in level1:
            sub = os.path.join(drv, nm)
            if not os.path.isdir(sub) or nm in ("$RECYCLE.BIN", "System Volume Information", "Windows"):
                continue
            add(os.path.join(sub, "JianyingPro Presets"))
            try:
                for nm2 in os.listdir(sub):
                    add(os.path.join(sub, nm2, "JianyingPro Presets"))
            except OSError:
                pass
    return cands


def _parse_preset_doc(doc: dict) -> dict:
    """把剪映 BeautyFace 预设 JSON 转成 {params, note}。value 为 0~1 的归一化值。"""
    params: dict[str, int] = {}
    for key in ("auto_beauty", "head_reshape"):
        for it in (doc.get(key) or []):
            if not isinstance(it, dict):
                continue
            nm = str(it.get("name") or "").strip()
            try:
                iv = int(round(float(it.get("value")) * 100))
            except Exception:
                continue
            if not nm or iv == 0:
                continue
            group = _NAME_TO_GROUP.get(nm, "其他")
            params[f"{group}|{nm}"] = iv

    notes: list[str] = []
    for m in (doc.get("makeup") or []):
        if not isinstance(m, dict):
            continue
        mname = str(m.get("name") or "").strip()
        adjs = []
        for a in (m.get("adjust_params") or []):
            if not isinstance(a, dict):
                continue
            an = str(a.get("name") or "")
            try:
                av = int(round(float(a.get("value", 0)) * 100))
            except Exception:
                av = 0
            if an and av:
                adjs.append(f"{_ADJUST_LABEL.get(an, an)} {av}")
        try:
            mv = m.get("value")
            if mv:
                pct = int(round(float(mv) * 100))
                if pct:
                    mname = f"{mname}（{pct}）" if mname else str(pct)
        except Exception:
            pass
        part = mname + ("：" + "、".join(adjs) if adjs else "")
        if part.strip():
            notes.append("美妆 " + part)

    sc = doc.get("skin_color_info") or {}
    if isinstance(sc, dict):
        sn = str(sc.get("name") or "").strip()
        sp = []
        for a in (sc.get("adjust_params") or []):
            if not isinstance(a, dict):
                continue
            an = str(a.get("name") or "")
            try:
                av = int(round(float(a.get("value", 0)) * 100))
            except Exception:
                av = 0
            if an.endswith("Intensity"):
                sp.append(f"强度 {av}")
            elif an.endswith("ColdWarm"):
                sp.append(f"冷暖 {av}")
        if sn and (sn != "自然" or sp):
            notes.append("肤色 " + sn + ("：" + "、".join(sp) if sp else ""))

    if (doc.get("manual_deformation") or {}).get("enable"):
        notes.append("含手动变形（捏脸）")
    return {"params": params, "note": "；".join(notes)}


def scan_beauty_presets(data_dir: str) -> list[dict]:
    """扫描剪映「美颜预设」目录（BeautyFace/*/*.json），返回完整预设列表。"""
    out: list[dict] = []
    seen = set()
    for root in find_preset_dirs(data_dir):
        bf = os.path.join(root, "BeautyFace")
        if not os.path.isdir(bf):
            continue
        try:
            names = sorted(os.listdir(bf))
        except OSError:
            continue
        for nm in names:
            ddir = os.path.join(bf, nm)
            if not os.path.isdir(ddir):
                continue
            try:
                jsons = [os.path.join(ddir, f) for f in os.listdir(ddir) if f.lower().endswith(".json")]
            except OSError:
                continue
            if not jsons:
                continue
            jsons.sort(key=lambda p: (os.path.splitext(os.path.basename(p))[0] != nm, p))
            jp = jsons[0]
            try:
                with open(jp, "r", encoding="utf-8", errors="ignore") as f:
                    doc = json.load(f)
            except Exception:
                continue
            if not isinstance(doc, dict):
                continue
            name = str(doc.get("name") or nm).strip() or nm
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            parsed = _parse_preset_doc(doc)
            out.append({
                "name": name,
                "dir": ddir,
                "json": jp,
                "params": parsed["params"],
                "note": parsed["note"],
            })
    return out


def import_presets(data_dir: str, presets_path: str) -> dict:
    """把剪映「美颜预设」导入为工具箱预设（按来源目录去重，重复导入会更新参数）。"""
    found = scan_beauty_presets(data_dir)
    existing = load_presets(presets_path)
    by_src = {p.get("srcKey"): p for p in existing if p.get("srcKey")}
    imported = 0
    updated = 0
    for it in found:
        key = "beautyface:" + os.path.normcase(it["dir"])
        rec = by_src.get(key)
        if rec is None:
            # 剪映里改名导致 srcKey 失效时，按名称匹配已有记录并更新 srcKey
            for p in existing:
                if p.get("source") == "jianying" and (p.get("name") or "").lower() == it["name"].lower():
                    rec = p
                    break
        if rec is not None:
            rec["srcKey"] = key
            rec["name"] = it["name"] or rec.get("name")
            rec["params"] = dict(it["params"])
            rec["note"] = it["note"]
            rec["updated"] = time.time()
            updated += 1
        else:
            entry = {
                "id": _new_id(),
                "person": it["name"],
                "name": it["name"],
                "overall": "",
                "overallIntensity": 60,
                "params": dict(it["params"]),
                "note": it["note"],
                "source": "jianying",
                "srcKey": key,
                "updated": time.time(),
            }
            existing.append(entry)
            by_src[key] = entry
            imported += 1
    if imported or updated:
        # 清理旧版「草稿导入」留下的无参数占位记录（source=draft 且无任何参数）
        existing = [p for p in existing if not (p.get("source") == "draft" and not (p.get("params") or {}))]
        save_presets(presets_path, existing)
    return {
        "ok": True,
        "mode": "presets",
        "found": len(found),
        "imported": imported,
        "updated": updated,
        "dirs": find_preset_dirs(data_dir),
        "presets": existing,
    }


# ───────────────────────── 写回剪映「美颜预设」目录（双向同步） ─────────────────────────

def _beautyface_root(data_dir: str) -> str | None:
    for d in find_preset_dirs(data_dir):
        bf = os.path.join(d, "BeautyFace")
        if os.path.isdir(bf):
            return bf
    return None


def _sanitize_preset_name(name: str) -> str:
    s = (name or "").strip()
    for ch in '\\/:*?"<>|':
        s = s.replace(ch, "_")
    return s[:120] or "未命名预设"


def _record_dir(rec: dict) -> str:
    key = str(rec.get("srcKey") or "")
    if key.lower().startswith("beautyface:"):
        return key[len("beautyface:"):]
    return ""


def _update_beautyface_config(bf: str, old_name: str | None = None, new_name: str | None = None) -> None:
    cfgp = os.path.join(bf, "config.json")
    names: list[str] = []
    try:
        with open(cfgp, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            names = [str(x.get("name")) for x in data if isinstance(x, dict) and x.get("name")]
    except Exception:
        pass
    try:
        dirs = [d for d in os.listdir(bf) if os.path.isdir(os.path.join(bf, d))]
    except OSError:
        return
    if old_name and new_name and old_name != new_name:
        names = [new_name if n == old_name else n for n in names]
    if new_name and new_name in dirs and new_name not in names:
        names.append(new_name)
    names = [n for n in names if n in dirs]
    seen = set(names)
    for d in dirs:
        if d not in seen:
            names.append(d)
            seen.add(d)
    try:
        with open(cfgp + ".tmp", "w", encoding="utf-8") as f:
            json.dump([{"name": n} for n in names], f, ensure_ascii=False, indent=4)
        os.replace(cfgp + ".tmp", cfgp)
    except Exception:
        pass


def _new_preset_doc(name: str, image_path: str) -> dict:
    return {
        "auto_beauty": [],
        "head_reshape": [],
        "id": str(uuid.uuid4()),
        "image_path": image_path,
        "makeup": [],
        "manual_deformation": {"enable": False, "hardness": 0.0, "intensity": 0.0, "protection": 0,
                               "resource_id": "", "size": 0, "third_resource_id": "", "vertex_list_path": ""},
        "name": name,
        "skin_color_info": {"adjust_params": [], "name": "", "resource_id": "", "third_resource_id": ""},
        "version": 1,
    }


def sync_preset_to_jianying(preset: dict, data_dir: str) -> dict:
    """把工具箱里的一条预设写回剪映 BeautyFace 目录。

    - 改名：重命名预设文件夹、json / png 文件，更新 name / image_path 与 config.json
    - 改参数：更新 auto_beauty / head_reshape 的 value（面板值 / 100），新参数自动补齐 resource id
    - 新预设：在 BeautyFace 下新建目录与 json
    """
    try:
        bf = _beautyface_root(data_dir)
        if not bf:
            return {"ok": False, "error": "未找到剪映美颜预设目录（BeautyFace）"}
        name = _sanitize_preset_name(preset.get("name") or preset.get("person") or "")
        old_dir = _record_dir(preset)
        doc = None
        target_dir = ""
        renamed_from = None
        if old_dir and os.path.isdir(old_dir):
            try:
                jsons = sorted(f for f in os.listdir(old_dir) if f.lower().endswith(".json"))
            except OSError:
                jsons = []
            for jf in jsons:
                try:
                    with open(os.path.join(old_dir, jf), "r", encoding="utf-8", errors="ignore") as f:
                        d = json.load(f)
                    if isinstance(d, dict):
                        doc = d
                        break
                except Exception:
                    continue
            if doc is None:
                doc = _new_preset_doc(name, os.path.join(old_dir, name + ".png"))
            old_base = os.path.basename(os.path.normpath(old_dir))
            if old_base != name:
                new_dir = os.path.join(bf, name)
                if os.path.exists(new_dir) and os.path.normcase(os.path.normpath(new_dir)) != os.path.normcase(os.path.normpath(old_dir)):
                    return {"ok": False, "error": f"剪映里已经存在名为「{name}」的预设，请换个名字"}
                os.rename(old_dir, new_dir)
                target_dir = new_dir
                renamed_from = old_base
                for f in os.listdir(new_dir):
                    fp = os.path.join(new_dir, f)
                    if not os.path.isfile(fp):
                        continue
                    low = f.lower()
                    if low.endswith(".json"):
                        dst = os.path.join(new_dir, name + ".json")
                    elif low.endswith(".png"):
                        dst = os.path.join(new_dir, name + ".png")
                    else:
                        continue
                    if os.path.normcase(fp) != os.path.normcase(dst):
                        try:
                            os.replace(fp, dst)
                        except OSError:
                            pass
            else:
                target_dir = old_dir
        else:
            target_dir = os.path.join(bf, name)
            if os.path.isdir(target_dir):
                try:
                    for jf in os.listdir(target_dir):
                        if jf.lower().endswith(".json"):
                            with open(os.path.join(target_dir, jf), "r", encoding="utf-8", errors="ignore") as f:
                                d = json.load(f)
                            if isinstance(d, dict):
                                doc = d
                                break
                except Exception:
                    pass
            else:
                os.makedirs(target_dir, exist_ok=True)
            if doc is None:
                doc = _new_preset_doc(name, os.path.join(target_dir, name + ".png"))

        doc["name"] = name
        doc["image_path"] = os.path.join(target_dir, name + ".png")
        warnings: list[str] = []

        def apply_array(arr_key: str, groups: tuple[str, ...]) -> None:
            arr = doc.get(arr_key)
            if not isinstance(arr, list):
                arr = []
                doc[arr_key] = arr
            existing = {}
            for it in arr:
                if isinstance(it, dict) and it.get("name"):
                    existing.setdefault(str(it.get("name")), it)
            targets: dict[str, float] = {}
            for k, v in (preset.get("params") or {}).items():
                if not isinstance(k, str) or "|" not in k:
                    continue
                g, pn = k.split("|", 1)
                if g not in groups:
                    continue
                try:
                    targets[pn] = round(float(v) / 100.0, 4)
                except Exception:
                    continue
            # 原有条目：未出现在工具箱参数里的归零（与面板“0 = 不调整”一致）
            for nm_, it in existing.items():
                it["value"] = targets.get(nm_, 0.0)
            # 新增条目：自动补 resource id
            for pn, val in targets.items():
                if pn in existing:
                    continue
                rid = _PANEL_RESOURCE.get(pn)
                if not rid:
                    warnings.append(pn)
                    continue
                arr.append({"name": pn, "resource_id": rid[0], "third_resource_id": rid[1], "value": val})

        apply_array("auto_beauty", ("肤质", "其他"))
        apply_array("head_reshape", ("脸型", "五官"))

        json_path = os.path.join(target_dir, name + ".json")
        with open(json_path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)
        os.replace(json_path + ".tmp", json_path)
        _update_beautyface_config(bf, renamed_from, name)
        return {"ok": True, "dir": target_dir, "srcKey": "beautyface:" + os.path.normcase(target_dir),
                "name": name, "warnings": warnings, "renamedFrom": renamed_from or ""}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def delete_jianying_preset(rec: dict) -> dict:
    """删除剪映 BeautyFace 中对应的预设目录，并更新 config.json。"""
    d = _record_dir(rec)
    if not d or not os.path.isdir(d):
        return {"ok": True, "deleted": False}
    try:
        bf = os.path.dirname(os.path.normpath(d))
        old_name = os.path.basename(os.path.normpath(d))
        import shutil
        shutil.rmtree(d)
        _update_beautyface_config(bf, old_name, None)
        return {"ok": True, "deleted": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def update_record(path: str, pid: str, fields: dict) -> dict | None:
    presets = load_presets(path)
    rec = next((p for p in presets if p.get("id") == pid), None)
    if rec is None:
        return None
    rec.update(fields)
    save_presets(path, presets)
    return rec


# ───────────────────────── 导出 TXT / SOP ─────────────────────────

def _ordered_params(preset: dict) -> list[tuple[str, str, float]]:
    """按面板顺序返回非零参数 [(分组, 参数名, 数值)]。"""
    params = preset.get("params") or {}
    out: list[tuple[str, str, float]] = []
    known = set()
    for g in PARAM_GROUPS:
        for pr in g["params"]:
            k = f"{g['name']}|{pr['name']}"
            known.add(k)
            v = params.get(k)
            if v not in (None, 0, 0.0, ""):
                out.append((g["name"], pr["name"], v))
    for k, v in params.items():
        if k in known or v in (None, 0, 0.0, ""):
            continue
        if "|" in k:
            gn, pn = k.split("|", 1)
        else:
            gn, pn = "其他", k
        out.append((gn, pn, v))
    return out


def _fmt_val(v) -> str:
    if isinstance(v, float) and abs(v - round(v)) < 0.001:
        return str(int(round(v)))
    return str(v)


def _overall_text(preset: dict) -> str:
    ov = preset.get("overall") or ""
    if not ov:
        return ""
    return f"{ov}（强度 {preset.get('overallIntensity', 60)}）"


def _param_line(preset: dict) -> str:
    items = _ordered_params(preset)
    if not items:
        return ""
    parts = []
    last_g = None
    for g, n, v in items:
        parts.append(f"{n} {_fmt_val(v)}")
    return "、".join(parts)


def _fmt_time(ts) -> str:
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(ts)))
    except Exception:
        return ""


def render_txt(presets: list[dict]) -> str:
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    lines = ["剪映美颜预设导出", f"导出时间：{now}", f"预设总数：{len(presets)}", ""]
    for p in presets:
        lines.append("=" * 44)
        lines.append(f"人物：{p.get('person') or '未命名'}")
        if p.get("name"):
            lines.append(f"预设：{p['name']}")
        src_label = {"draft": "剪映草稿导入", "jianying": "剪映预设导入"}.get(p.get('source'), "手动录入")
        lines.append(f"来源：{src_label}")
        ov = _overall_text(p)
        if ov:
            lines.append(f"整体美颜：{ov}")
        by_group: dict[str, list[str]] = {}
        for g, n, v in _ordered_params(p):
            by_group.setdefault(g, []).append(f"{n} {_fmt_val(v)}")
        for g in GROUP_NAMES:
            if g in by_group:
                lines.append(f"{g}：" + "、".join(by_group[g]))
        for g, vals in by_group.items():
            if g not in GROUP_NAMES:
                lines.append(f"{g}：" + "、".join(vals))
        if p.get("note"):
            lines.append(f"备注：{p['note']}")
        if p.get("updated"):
            lines.append(f"更新时间：{_fmt_time(p['updated'])}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_sop(presets: list[dict]) -> str:
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "剪映美颜参数 SOP（标准作业程序）",
        "=" * 52,
        f"生成时间：{now}",
        "适用软件：剪映专业版 · 人像美颜面板",
        "使用方法：按人物名查找对应参数，在剪映美颜面板中逐项设置；未列出的参数保持默认。",
        "",
    ]
    for i, p in enumerate(presets, 1):
        lines.append(f"【{i}】人物：{p.get('person') or '未命名'}")
        ov = _overall_text(p)
        if ov:
            lines.append(f"    整体预设：{ov}")
        pl = _param_line(p)
        if pl:
            lines.append(f"    美颜参数：{pl}")
        if p.get("note"):
            lines.append(f"    备注：{p['note']}")
        lines.append("")
    lines += ["-" * 52, "速查（人物名-美颜参数）："]
    for p in presets:
        bits = []
        if p.get("overall"):
            bits.append(f"整体预设:{p['overall']}({p.get('overallIntensity', 60)})")
        for g, n, v in _ordered_params(p):
            bits.append(f"{n}:{_fmt_val(v)}")
        body = "；".join(bits) if bits else "（未设置参数）"
        lines.append(f"{p.get('person') or '未命名'} - {body}")
    return "\n".join(lines) + "\n"


def export_presets(presets_path: str, ids: list[str] | None, fmt: str, dest: str) -> dict:
    presets = load_presets(presets_path)
    if ids:
        idset = set(ids)
        presets = [p for p in presets if p.get("id") in idset]
    presets.sort(key=lambda p: ((p.get("person") or "").lower(), (p.get("name") or "").lower()))
    if not presets:
        return {"ok": False, "error": "没有可导出的预设"}
    dest = os.path.abspath(os.path.expanduser(dest.strip()))
    os.makedirs(dest, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    files = []
    fmt = (fmt or "both").lower()
    if fmt in ("txt", "both"):
        fp = os.path.join(dest, f"剪映美颜预设_{ts}.txt")
        with open(fp, "w", encoding="utf-8-sig") as f:
            f.write(render_txt(presets))
        files.append({"name": os.path.basename(fp), "path": fp, "kind": "txt"})
    if fmt in ("sop", "both"):
        fp = os.path.join(dest, f"剪映美颜SOP_{ts}.txt")
        with open(fp, "w", encoding="utf-8-sig") as f:
            f.write(render_sop(presets))
        files.append({"name": os.path.basename(fp), "path": fp, "kind": "sop"})
    if not files:
        return {"ok": False, "error": "未知的导出格式"}
    return {"ok": True, "files": files, "dest": dest, "count": len(presets)}


def api_state(presets_path: str) -> dict:
    return {
        "presets": load_presets(presets_path),
        "overallPresets": OVERALL_PRESETS,
        "groups": PARAM_GROUPS,
    }
