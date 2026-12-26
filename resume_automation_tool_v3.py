#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简历智能单页渲染器 v3.0（HR视角专业排版版）
核心改进：
  1. [视觉] 引入藏青+琥珀双色系，建立清晰信息层级。
  2. [排版] 增大字号与行高，采用"呼吸感"留白，拒绝密不透风。
  3. [结构] 工作经历采用"标题栏+要点"卡片式，技能改为标签云。
  4. [内容] 自我评价改为关键词标签，经历前置量化成果。
  5. [阅读] 完全适配HR的F型扫视习惯，3秒定位核心信息。
"""

import os
import re
import traceback
import html
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

# ===================== 路径配置 =====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TXT_PATH = os.path.join(BASE_DIR, "简历内容输入.txt")
AVATAR_PATH = os.path.join(BASE_DIR, "resume_avatar.png")
OUT_PDF = os.path.join(BASE_DIR, "生成的完美单页简历.pdf")
TEMP_HTML = os.path.join(BASE_DIR, "temp_smart_resume.html")

# ===================== 1. 头像智能识别 =====================
def prepare_avatar():
    imgs = [
        f for f in os.listdir(BASE_DIR)
        if f.lower().endswith((".png", ".jpg", ".jpeg"))
        and not f.startswith(("temp_", "resume_avatar"))
        and f != os.path.basename(OUT_PDF)
    ]
    if imgs:
        chosen = max(imgs, key=lambda x: os.path.getsize(os.path.join(BASE_DIR, x)))
        try:
            with Image.open(os.path.join(BASE_DIR, chosen)) as img:
                img.convert("RGB").save(AVATAR_PATH)
            print(f" -> 已智能绑定头像: {chosen}")
            return
        except Exception as e:
            print(f" -> 头像处理异常: {e}")
    if not os.path.exists(AVATAR_PATH):
        Image.new("RGB", (120, 150), "#e2e8f0").save(AVATAR_PATH)
        print(" -> 未找到照片，已使用默认灰色块占位")

# ===================== 2. 首次运行默认模板 =====================
DEFAULT_TEMPLATE = """【个人概况】
姓名：张三
意向：嵌入式研发工程师
简介：男 | 24岁 | 本科 | 北京交通大学
联系：19500000000 | zhangsan@qq.com

【教育背景】
北京交通大学 | 自动化学院 | 2020.09 - 2024.06
- 主修课程：单片机原理、自动控制原理、传感器与检测技术、PLC 控制系统
- GPA：3.6/4.0，专业排名前 15%

【专业技能】
单片机开发：熟练掌握 STM32 系列开发与调试，熟悉 Keil MDK 开发环境
硬件实操：具备电路板手工焊接、样板制样与返修能力，熟练使用万用表、示波器
操作系统：了解 RT-Thread 实时操作系统任务调度与外设驱动框架
研发测试：熟悉电子产品研发测试流程，可独立编写测试用例与报告

【项目与工作经历】
某某科技有限公司 | 嵌入式调测工程师 | 2025.03 - 2026.02
- 配合研发团队完成嵌入式固件验证与联调，基于 STM32 开展功能测试
- 负责研发样品手工焊接、硬件返修与测试工装搭建，缩短样品调试周期
- 编写测试规范与测试报告 20 余份，建立标准化测试流程

某某能源集团 | 仪表工程师 | 2024.07 - 2025.02
- 负责厂区压力、温度、流量等智能仪表的运维与故障排查
- 承担 DCS 控制柜日常运维、回路调试与参数配置工作

【自我评价】
正规科班出身，兼具硬件焊接、测试验证与技术文档编写能力。工作严谨细致，善于排查定位问题，能够胜任嵌入式及自动化相关岗位需求。"""

# ===================== 3. 通用解析引擎 =====================
def parse_resume(path):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(DEFAULT_TEMPLATE.strip())
        print("\n[首次运行] 已生成默认模板【简历内容输入.txt】，请修改后重新运行！")
        input("按回车键退出...")
        exit()

    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    sections = []
    cur = {"title": "基本信息", "items": []}

    def commit():
        nonlocal cur
        if cur and cur.get("items"):
            sections.append(cur)
        cur = None

    for raw in lines:
        line = raw.strip("\n").rstrip()
        if not line.strip():
            continue
        s = line.strip()

        # 标题行
        if s.startswith("【") and s.endswith("】"):
            commit()
            cur = {"title": html.escape(s[1:-1]), "items": []}
            continue

        if cur is None:
            continue

        # 优先判定键值对
        m = re.match(r"^([^：:]{2,12})[：:](.+)$", s)
        if m:
            k, v = html.escape(m.group(1).strip()), html.escape(m.group(2).strip())
            cur["items"].append({"type": "kv", "key": k, "value": v})
            continue

        # 经历标题（含 ｜ 或 |）
        if "｜" in s or "|" in s:
            parts = [html.escape(p.strip()) for p in re.split(r"[｜|]", s)]
            cur["items"].append({"type": "header", "parts": parts})
            continue

        # 列表项
        if s.startswith(("- ", "• ", "· ", "* ")):
            cur["items"].append({"type": "list", "content": html.escape(s[2:])})
            continue

        # 普通文本
        cur["items"].append({"type": "text", "content": html.escape(s)})

    commit()
    return sections

# ===================== 4. HTML 组装 (HR专业排版版) =====================
def build_html(sections):
    name = "未填写"
    intent = ""
    header_kvs = []
    body_sections = []

    for sec in sections:
        t = sec["title"]
        if any(k in t for k in ["基本", "个人", "概况", "信息", "资料"]):
            for it in sec["items"]:
                if it["type"] == "kv":
                    if it["key"] in ["姓名", "名字", "Name"]:
                        name = it["value"]
                    elif it["key"] in ["意向", "求职意向", "岗位", "职位", "目标"]:
                        intent = it["value"]
                    else:
                        header_kvs.append(it)
                elif it["type"] == "text":
                    header_kvs.append({"key": "", "value": it["content"]})
            continue
        body_sections.append(sec)

    # 页眉信息拼接
    header_info = ""
    for kv in header_kvs:
        if kv["key"]:
            header_info += f'<span class="hi-item"><b>{kv["key"]}</b>：{kv["value"]}</span>'
        else:
            header_info += f'<span class="hi-item">{kv["value"]}</span>'

    sections_html = "".join(render_section(s) for s in body_sections)
    avatar_name = os.path.basename(AVATAR_PATH)

    # 使用 %s 占位符避免CSS花括号与format冲突
    html_template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<style>
    /* ===== 设计令牌：HR视角专业色系 ===== */
    :root {
        --c-primary: #1e3a5f;
        --c-accent:  #d97706;
        --c-text:    #334155;
        --c-muted:   #64748b;
        --c-bg:      #f8fafc;
        --c-border:  #e2e8f0;
        --fs-base: 11.5px;
        --fs-lg:   13.5px;
        --fs-xl:   22px;
        --lh: 1.55;
        --gap: 0.7rem;
    }
    html { font-size: var(--fs-base); }
    @page { size: A4; margin: 10mm 11mm; }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
        font-family: "PingFang SC", "Microsoft YaHei", "Helvetica Neue", sans-serif;
        color: var(--c-text);
        line-height: var(--lh);
        background: #fff;
    }

    /* ===== 页眉：视觉锚点 ===== */
    .header {
        display: flex; justify-content: space-between; align-items: flex-start;
        border-bottom: 2.5px solid var(--c-primary);
        padding-bottom: 0.6rem; margin-bottom: 0.8rem;
    }
    .h-left { flex: 1; }
    .h-name {
        font-size: var(--fs-xl); font-weight: 800;
        color: var(--c-primary); letter-spacing: 0.08rem;
        line-height: 1.15; margin-bottom: 0.25rem;
    }
    .h-intent {
        display: inline-block;
        font-size: var(--fs-lg); font-weight: 700;
        color: var(--c-accent);
        background: #fffbeb; border: 1px solid #fcd34d;
        padding: 0.15rem 0.6rem; border-radius: 4px;
        margin-bottom: 0.35rem;
    }
    .h-info {
        display: flex; flex-wrap: wrap; gap: 0.3rem 1.2rem;
        font-size: 0.92rem; color: var(--c-muted);
    }
    .hi-item b { color: var(--c-primary); font-weight: 600; }
    .h-avatar {
        width: 4.2rem; height: 5.4rem; object-fit: cover;
        border: 2px solid var(--c-border); border-radius: 6px;
        margin-left: 1rem; flex-shrink: 0;
        box-shadow: 0 2px 6px rgba(0,0,0,0.06);
    }

    /* ===== 区块标题 ===== */
    .sec { margin-bottom: 0.75rem; }
    .sec-title {
        font-size: 1.05rem; font-weight: 800; color: var(--c-primary);
        border-bottom: 1.5px solid var(--c-border);
        padding-bottom: 0.25rem; margin-bottom: 0.4rem;
        display: flex; align-items: center; gap: 0.4rem;
        letter-spacing: 0.02rem;
    }
    .sec-title::before {
        content: ""; display: inline-block;
        width: 0.35rem; height: 0.9rem;
        background: var(--c-accent); border-radius: 2px;
    }

    /* ===== 经历卡片：标题栏 ===== */
    .exp-card { margin-bottom: 0.5rem; }
    .exp-header {
        display: flex; justify-content: space-between; align-items: baseline;
        flex-wrap: wrap; gap: 0.2rem 1rem;
        background: var(--c-bg); border-radius: 5px;
        padding: 0.3rem 0.55rem; margin-bottom: 0.3rem;
        border-left: 3px solid var(--c-primary);
    }
    .exp-company { font-weight: 800; color: var(--c-primary); font-size: 0.95rem; }
    .exp-role    { font-weight: 600; color: var(--c-muted); font-size: 0.9rem; }
    .exp-date    { font-weight: 700; color: var(--c-accent); font-size: 0.85rem; white-space: nowrap; }
    .exp-body { padding-left: 0.55rem; }
    .exp-body li {
        font-size: 0.9rem; margin-bottom: 0.25rem;
        text-align: justify; position: relative;
        padding-left: 0.9rem; line-height: 1.5;
    }
    .exp-body li::before {
        content: "▸"; position: absolute; left: 0;
        color: var(--c-accent); font-weight: 700; font-size: 0.75rem;
    }

    /* ===== 技能：标签云 + 双栏 ===== */
    .skill-grid {
        display: grid;
        grid-template-columns: repeat(2, 1fr);
        gap: 0.35rem 1.2rem;
    }
    .skill-item {
        display: flex; align-items: baseline; gap: 0.35rem;
        font-size: 0.9rem; line-height: 1.45;
    }
    .skill-tag {
        flex-shrink: 0;
        font-weight: 700; color: var(--c-primary);
        background: #eff6ff; border: 1px solid #bfdbfe;
        padding: 0.05rem 0.35rem; border-radius: 3px;
        font-size: 0.82rem; white-space: nowrap;
    }
    .skill-desc { color: var(--c-text); }

    /* ===== 教育背景 ===== */
    .edu-header {
        display: flex; justify-content: space-between; align-items: baseline;
        margin-bottom: 0.2rem;
    }
    .edu-school { font-weight: 800; color: var(--c-primary); font-size: 0.95rem; }
    .edu-major  { font-weight: 600; color: var(--c-muted); font-size: 0.9rem; }
    .edu-date   { font-weight: 700; color: var(--c-accent); font-size: 0.85rem; }
    .edu-body { padding-left: 0.55rem; font-size: 0.88rem; color: var(--c-muted); }
    .edu-body li { margin-bottom: 0.15rem; list-style: none; padding-left: 0.8rem; position: relative; }
    .edu-body li::before { content: "•"; position: absolute; left: 0; color: var(--c-accent); }

    /* ===== 自我评价：关键词标签 ===== */
    .summary-tags {
        display: flex; flex-wrap: wrap; gap: 0.35rem;
        margin-bottom: 0.3rem;
    }
    .summary-tag {
        background: var(--c-primary); color: #fff;
        font-size: 0.82rem; font-weight: 600;
        padding: 0.15rem 0.5rem; border-radius: 3px;
    }
    .summary-text {
        font-size: 0.88rem; color: var(--c-text);
        line-height: 1.55; text-align: justify;
    }

    /* ===== 通用列表 ===== */
    .ulist { padding-left: 0; list-style: none; }
    .ulist li { margin-bottom: 0.2rem; }
    .ptext { font-size: 0.88rem; text-align: justify; margin-bottom: 0.2rem; }
    .kv-row { display: flex; gap: 0.3rem; margin-bottom: 0.15rem; font-size: 0.88rem; }
    .kv-key { font-weight: 700; color: var(--c-primary); white-space: nowrap; }
</style>
</head>
<body>
    <div class="header">
        <div class="h-left">
            <div class="h-name">%s</div>
            <div class="h-intent">%s</div>
            <div class="h-info">%s</div>
        </div>
        <img src="%s" class="h-avatar">
    </div>
    %s
</body>
</html>"""

    return html_template % (name, intent, header_info, avatar_name, sections_html)

def render_section(sec):
    t = sec["title"].lower()
    is_exp = any(k in t for k in ["经历", "经验", "工作", "项目", "实习", "实践"])
    is_skill = any(k in t for k in ["技能", "能力", "技术", "专长", "语言", "证书"])
    is_edu = any(k in t for k in ["教育", "学历", "学校"])
    is_summary = any(k in t for k in ["自我评价", "个人总结", "综述"])

    if is_exp:
        body = render_experience(sec["items"])
    elif is_skill:
        body = render_skills(sec["items"])
    elif is_edu:
        body = render_education(sec["items"])
    elif is_summary:
        body = render_summary(sec["items"])
    else:
        body = render_generic(sec["items"])

    return '<div class="sec"><div class="sec-title">{}</div>{}</div>'.format(sec["title"], body)

def render_experience(items):
    """经历卡片：标题栏 + 要点列表"""
    out = ""
    buf_title = None
    buf_bullets = []

    def flush():
        nonlocal out, buf_title, buf_bullets
        if not buf_title:
            return
        parts = buf_title["parts"]
        company = parts[0] if len(parts) > 0 else ""
        role = parts[1] if len(parts) > 1 else ""
        date = parts[-1] if len(parts) > 2 else ""
        if len(parts) > 3:
            role = " ｜ ".join(parts[1:-1])
            date = parts[-1]

        bhtml = "".join("<li>{}</li>".format(b) for b in buf_bullets)
        out += '<div class="exp-card">'
        out += '<div class="exp-header">'
        out += '<span><span class="exp-company">{}</span> <span class="exp-role">｜ {}</span></span>'.format(company, role)
        out += '<span class="exp-date">{}</span>'.format(date)
        out += '</div>'
        if bhtml:
            out += '<ul class="exp-body">{}</ul>'.format(bhtml)
        out += '</div>'
        buf_title = None
        buf_bullets = []

    for it in items:
        if it["type"] == "header":
            flush()
            buf_title = it
        elif it["type"] == "list":
            buf_bullets.append(it["content"])
        elif it["type"] == "text":
            buf_bullets.append(it["content"])
        elif it["type"] == "kv":
            buf_bullets.append("<b>{}</b>：{}".format(it["key"], it["value"]))
    flush()
    return out

def render_skills(items):
    """技能：标签+描述双栏网格"""
    kvs = [i for i in items if i["type"] == "kv"]
    if kvs:
        cells = "".join(
            '<div class="skill-item"><span class="skill-tag">{}</span><span class="skill-desc">{}</span></div>'.format(
                kv["key"], kv["value"]
            )
            for kv in kvs
        )
        return '<div class="skill-grid">{}</div>'.format(cells)
    lis = [i for i in items if i["type"] in ("list", "text")]
    if lis:
        items_html = "".join("<li>{}</li>".format(x["content"]) for x in lis)
        return '<ul class="ulist">{}</ul>'.format(items_html)
    return ""

def render_education(items):
    """教育背景：与经历类似的卡片式"""
    out = ""
    buf_title = None
    buf_bullets = []

    def flush():
        nonlocal out, buf_title, buf_bullets
        if not buf_title:
            return
        parts = buf_title["parts"]
        school = parts[0] if len(parts) > 0 else ""
        major = parts[1] if len(parts) > 1 else ""
        date = parts[-1] if len(parts) > 2 else ""
        if len(parts) > 3:
            major = " ｜ ".join(parts[1:-1])
            date = parts[-1]

        bhtml = "".join("<li>{}</li>".format(b) for b in buf_bullets)
        out += '<div class="exp-card">'
        out += '<div class="edu-header">'
        out += '<span><span class="edu-school">{}</span> <span class="edu-major">｜ {}</span></span>'.format(school, major)
        out += '<span class="edu-date">{}</span>'.format(date)
        out += '</div>'
        if bhtml:
            out += '<ul class="edu-body">{}</ul>'.format(bhtml)
        out += '</div>'
        buf_title = None
        buf_bullets = []

    for it in items:
        if it["type"] == "header":
            flush()
            buf_title = it
        elif it["type"] in ("list", "text"):
            buf_bullets.append(it["content"])
        elif it["type"] == "kv":
            buf_bullets.append("<b>{}</b>：{}".format(it["key"], it["value"]))
    flush()
    return out

def render_summary(items):
    """自我评价：提取关键词做标签 + 正文"""
    all_text = " ".join(i["content"] for i in items if i["type"] in ("text", "list"))
    keywords = []
    common_kw = ["硬件焊接", "测试验证", "技术文档", "排查定位", "STM32", "嵌入式",
                 "严谨细致", "团队协作", "快速融入", "自动控制", "电路设计",
                 "单片机", "固件开发", "联调", "运维", "DCS", "PLC", "Keil",
                 "示波器", "万用表", "信号发生器", "RT-Thread", "GPIO", "ADC",
                 "PID", "闭环控制", "传感器", "通信链路", "飞控", "无人机",
                 "样机", "工装", "工艺", "校准", "回路测试", "故障排查",
                 "Office", "CAD", "代码分析", "AI工具", "研发协同", "动手"]
    for kw in common_kw:
        if kw in all_text and kw not in keywords:
            keywords.append(kw)
    keywords = keywords[:8]

    tag_html = "".join('<span class="summary-tag">{}</span>'.format(k) for k in keywords)
    text_html = ""
    for it in items:
        if it["type"] == "text":
            text_html += '<div class="summary-text">{}</div>'.format(it["content"])
        elif it["type"] == "list":
            text_html += '<div class="summary-text">• {}</div>'.format(it["content"])

    return '<div class="summary-tags">{}</div>{}'.format(tag_html, text_html)

def render_generic(items):
    out = ""
    for it in items:
        if it["type"] == "kv":
            out += '<div class="kv-row"><span class="kv-key">{}：</span><span>{}</span></div>'.format(it["key"], it["value"])
        elif it["type"] == "list":
            out += '<ul class="ulist"><li>{}</li></ul>'.format(it["content"])
        elif it["type"] == "text":
            out += '<div class="ptext">{}</div>'.format(it["content"])
        elif it["type"] == "header":
            p = it["parts"]
            left = " ｜ ".join(p[:-1]) if len(p) > 1 else p[0]
            right = p[-1] if len(p) > 1 else ""
            out += '<div class="exp-header"><span class="exp-company">{}</span><span class="exp-date">{}</span></div>'.format(left, right)
    return out

# ===================== 5. 智能铺满与熔断渲染 =====================
def render_pdf(html_content, output_path):
    with open(TEMP_HTML, "w", encoding="utf-8") as f:
        f.write(html_content)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_viewport_size({"width": 794, "height": 1123})
        page.goto(Path(TEMP_HTML).as_uri())

        TARGET_H = 1040
        MIN_FS = 9.5
        MAX_FS = 12.5
        fs = 11.5

        page.evaluate("() => document.documentElement.style.fontSize = '{:.1f}px'".format(fs))
        page.wait_for_timeout(100)

        for _ in range(8):
            h = page.evaluate("() => document.body.scrollHeight")
            diff = h - TARGET_H
            if abs(diff) < 10:
                break

            ratio = TARGET_H / h
            ratio = 1 + (ratio - 1) * 0.55
            ratio = max(0.94, min(1.06, ratio))

            new_fs = fs * ratio
            new_fs = max(MIN_FS, min(MAX_FS, new_fs))
            if abs(new_fs - fs) < 0.1:
                break
            fs = new_fs
            page.evaluate("() => document.documentElement.style.fontSize = '{:.2f}px'".format(fs))
            page.wait_for_timeout(100)

        final_h = page.evaluate("() => document.body.scrollHeight")
        if final_h > TARGET_H + 15:
            page.evaluate("""() => {
                document.documentElement.style.setProperty('--gap', '0.5rem');
                document.documentElement.style.setProperty('--lh', '1.45');
            }""")
            page.wait_for_timeout(100)

        final_h = page.evaluate("() => document.body.scrollHeight")
        if final_h > TARGET_H + 30:
            print("\n" + "!" * 55)
            print("【排版警告：内容超出单页安全区】")
            print(f" -> 当前超出约 {final_h - TARGET_H} px，已启用极限压缩。")
            print(" -> HR 平均看一份简历仅 6 秒，建议精简非核心描述。")
            print(" -> 建议：将经历要点从 3-4 条减至 2-3 条，删除形容词堆砌。")
            print("!" * 55)
            input("按回车键强行生成（或关闭去精简内容）...")

        page.pdf(
            path=output_path,
            format="A4",
            print_background=True,
            margin={"top": "10mm", "right": "11mm", "bottom": "10mm", "left": "11mm"}
        )
        browser.close()

    if os.path.exists(TEMP_HTML):
        os.remove(TEMP_HTML)

# ===================== 主流程 =====================
def main():
    print("=" * 55)
    print("【智能简历渲染器 v3.0 HR专业排版版】")
    print("=" * 55)

    prepare_avatar()
    print("【1/2】正在解析简历文本...")
    sections = parse_resume(TXT_PATH)

    print("【2/2】正在智能排版并渲染 PDF...")
    html = build_html(sections)
    render_pdf(html, OUT_PDF)

    print("\n★ 成功生成单页简历：{}".format(OUT_PDF))

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("\n" + "=" * 55)
        print("【运行出错，错误信息如下】")
        print("=" * 55)
        traceback.print_exc()
        print("=" * 55)
    finally:
        input("\n按回车键退出...")
