---
name: shl-brand
description: >
  SHL brand guidelines, templates, and production rules for creating on-brand content.
  Primarily used for PowerPoint decks but also covers brand colors, typography, and
  formatting for any SHL-branded output. ALWAYS use this skill when the user asks to
  create, edit, or build a PowerPoint, deck, slides, or presentation for SHL. Also
  trigger when the user mentions SHL brand colors, SHL templates, or asks for any
  SHL-branded document. If you see a request for slides, a deck, or a presentation
  and the user works at SHL, this skill applies - even if they don't explicitly say
  "SHL branded." This skill provides the official template files and brand rules that
  must be followed for all SHL presentations.
---

# SHL Brand Skill

## Quick Reference

| Need | Action |
|------|--------|
| Build a new SHL deck | Use the editing workflow with the .potx template |
| Edit an existing SHL deck | Use the editing workflow with that deck as the base |
| Look up brand colors/fonts | See Brand Identity below |
| Understand slide layouts | See Template Layout Guide below |

---

## Template Files

Two template files are bundled in `assets/`:

- **SHL_Powerpoint_Template_2026.potx** - The official 2026 SHL template with all layouts, themes, and brand elements. This is the primary template for new decks.

### How to Use the Templates

The .potx file is a PowerPoint template (internally a zip like .pptx). The pptx editing tools expect a .pptx extension, so copy and rename before unpacking:

```bash
cp <skill_path>/assets/SHL_Powerpoint_Template_2026.potx /home/claude/shl_template.pptx
```

Then follow the standard pptx editing workflow (unpack, select slides, edit content, clean, pack).

**IMPORTANT:** The .potx unpack script may reject the .potx extension. Always copy and rename to .pptx first.

---

## Brand Identity

### Colors

**Primary palette (green/grey) - use for all internal and most external decks:**

| Name | Hex | RGB | Usage |
|------|-----|-----|-------|
| SHL Darkest Green | #1B5700 | 27, 87, 0 | Titles, header text |
| SHL Darker Green | #468529 | 70, 133, 41 | Secondary headers |
| SHL Green (Bright) | #78D64B | 120, 214, 75 | Accents, badges, numbered items |
| SHL Grey 1 (Charcoal) | #353535 | 53, 53, 53 | Body text |
| SHL Grey 2 | #6E6E6E | 110, 110, 110 | Secondary text, captions |
| SHL Grey 3 | #BFBFBF | 191, 191, 191 | Borders, dividers |
| SHL Grey 4 | #F4F4F4 | 244, 244, 244 | Card/section backgrounds |
| White | #FFFFFF | 255, 255, 255 | Slide backgrounds |

**Blue palette - client-facing presentations ONLY (slides 45-55 in template):**

| Name | Hex | RGB |
|------|-----|-----|
| SHL Darkest Blue | #005275 | 0, 82, 117 |
| SHL Darker Blue | #007BB0 | 0, 123, 176 |
| SHL Blue | #00BCE8 | 0, 188, 232 |

**Never mix blue and green slides in the same deck.**

### Typography

| Element | Font | Size | Color | Weight |
|---------|------|------|-------|--------|
| Slide titles | Arial Black | 24-36pt | #1B5700 (dark green) | Bold |
| Section headers | Arial Black | 18-24pt | #1B5700 or #353535 | Bold |
| Body text | Arial | 12-16pt | #353535 (charcoal) | Regular |
| Captions/footnotes | Arial | 9-11pt | #6E6E6E | Regular |
| Accent badges/numbers | Arial Black | 14-18pt | White on #78D64B circles | Bold |

### Formatting Rules

- Left-align titles (never center)
- No heavy header bars or colored stripe decorations
- Green accent badges for numbered items (bright green #78D64B circles with white text)
- Light grey (#F4F4F4) for card/section backgrounds
- Medium grey (#BFBFBF) for borders
- All card/box shapes use straight edges (RECTANGLE), never rounded corners (ROUNDED_RECTANGLE)
- SHL logo appears in footer (inherited from template)
- Copyright text appears in footer (inherited from template)
- Slide numbers appear in footer (inherited from template)
- American English spelling always (organize, not organise; color, not colour)

---

## Template Layout Guide

The .potx contains 55 slides organized into two themes. Use only the green/grey theme (slides 1-44) unless specifically building a client-facing blue deck.

### Green/Grey Theme Layouts

| Slides | Type | Description | When to Use |
|--------|------|-------------|-------------|
| 2 | Title | Dark green background with green triangle accent, title + subtitle | Opening/cover slide |
| 3 | Title variant | Dark background with image area | Cover with visual |
| 4 | Full green | Solid dark green background | Section divider |
| 5 | Speaker grid | 4x2 grid of speaker name placeholders | Speaker/team introductions |
| 6 | Half image | Left content, right image area (dark) | Visual + text |
| 7-10 | Agenda | Green left sidebar with numbered items (3, 5, 7, 9 item variants) | Table of contents / agenda |
| 11-12 | Section divider | Dark/green with dot pattern header, title + subtitle | Major section breaks |
| 13-14 | Content (blank) | White/light background, minimal structure | Flexible content slides |
| 15 | Bullet points | Title + multi-level bullet list | Text-heavy content |
| 16 | Content (minimal) | Light background, dot pattern header | General content |
| 17-18 | Image slides | Dark background, full/large image area | Screenshots, diagrams |
| 19-20 | Device mockup | Laptop/device frame with content area | Product/UI screenshots |
| 21 | Two-column cards | 2 bordered card areas side by side | Comparisons, two concepts |
| 22 | Three-column cards | 3 bordered card areas | Three options/pillars |
| 23 | Four-column numbered | 4 columns with numbered circle headers | Process steps, 4 items |
| 24 | Four-column with green accent | 4 columns, first highlighted green | Featured option + 3 others |
| 25 | Six-card grid | 2x3 grid of bordered cards | Multiple items/features |
| 26 | Four-card grid | 2x2 grid of bordered cards | Four concepts |
| 27-30 | Content variants | Light backgrounds with varying header styles | General content |
| 31 | Bar chart + grid | Chart area with image grid | Data + visual evidence |
| 32 | Timeline/bar | Horizontal bar with content area | Timelines, progress |
| 33 | Data table | Green header row, alternating row table | Tabular data |
| 34 | Chart v1 (light) | Three donut/circle charts on white | Metrics, KPIs |
| 35 | Chart v2 (dark) | Three donut/circle charts on dark | Metrics, KPIs (dark variant) |
| 36 | Screen content | Laptop mockup with text areas | Product demos |
| 37 | Device showcase | Phone, tablet, laptop frames | Multi-device display |
| 38 | Client logo | Dark background with client logo placeholder | Co-branded slides |
| 39-40 | Section dividers (green) | Green variants of section break | Section transitions |
| 41-42 | Thank You | Green/dark variants | Closing slides |
| 43 | Icons (green/grey) | Icon reference sheet | Not for presentations - reference only |
| 44 | Icons (white) | Icon reference sheet (dark bg) | Not for presentations - reference only |

### Blue Theme Layouts (Client-Facing Only)

| Slides | Type | Description |
|--------|------|-------------|
| 45-46 | Agenda | Blue sidebar with numbered items |
| 47 | Content | Blue background, light text |
| 48 | Section divider | Blue with dot pattern |
| 49 | Full blue | Solid blue background |
| 50-51 | Content | Blue variants |
| 52 | Cards + grid | Blue with card layout |
| 53 | Section divider | Blue with dot pattern (variant) |
| 54 | Thank You | Blue closing slide |
| 55 | Icons (blue/grey) | Icon reference - not for presentations |

---

## Slide Selection Guidance

When building a deck, select layouts based on content type:

- **Cover:** Slide 2 (standard) or 3 (with image)
- **Agenda/TOC:** Slides 7-10 depending on item count
- **Section dividers:** Slides 11-12 (dark with dot pattern)
- **Text-heavy content:** Slide 15 (bullets) or 13-14, 16 (open content)
- **Comparisons/options:** Slide 21 (two), 22 (three), 23 (four)
- **Process/steps:** Slide 23 (numbered columns)
- **Data tables:** Slide 33
- **Metrics/KPIs:** Slides 34-35
- **Screenshots/product:** Slides 19-20, 36
- **Closing:** Slides 41-42

**Vary layouts across the deck.** Do not use the same content layout for consecutive slides. Alternate between card layouts, content slides, and visual slides to maintain visual interest.

---

## Production Checklist

Before delivering any SHL deck:

1. Validate output with python-pptx: `python -c "from pptx import Presentation; Presentation('output.pptx')"`
2. Check for leftover placeholder text: `extract-text output.pptx | grep -iE "\bx{3,}\b|lorem|ipsum|\bTODO|\[insert|placeholder|Speaker Name|Chart text|Text goes here|Bullet point|Bullet sub"`
3. Verify no duplicate Override entries in [Content_Types].xml
4. Confirm all text uses American English spelling
5. Confirm no blue/green mixing if using single theme
6. Visual QA via thumbnail conversion

---

## Production Patterns

This section captures patterns that have been validated in real builds. Follow these when building decks programmatically - they prevent specific failure modes that are otherwise easy to hit.

### Build Workflow Decision

Two viable build paths:

1. **Unpack/edit/repack XML** - Best for small edits to an existing deck (a few text changes, swap an image). Use `/mnt/skills/public/pptx/scripts/office/unpack.py` and `pack.py` and edit XML directly.

2. **python-pptx with template as base** - Best for building a new deck from scratch with the SHL template, especially when many custom shapes (cards, tables, callouts, badges) are needed. This is the recommended path for any deck with more than ~3 slides of original content.

The skill description says "use the editing workflow not pptxgenjs" - that means do not use pptxgenjs (a JavaScript library). python-pptx is the standard programmatic tool and is fully supported.

### Converting .potx to a python-pptx-loadable .pptx

python-pptx cannot load .potx files directly - it raises `ValueError: ... is not a PowerPoint file, content type is 'application/vnd.openxmlformats-officedocument.presentationml.template.main+xml'`.

Workflow to convert:

```bash
# 1. Copy the .potx to a working .pptx name
cp /mnt/skills/user/shl-brand/assets/SHL_Powerpoint_Template_2026.potx /home/claude/template.pptx

# 2. Unpack
python /mnt/skills/public/pptx/scripts/office/unpack.py template.pptx unpacked/

# 3. Change content type from template to presentation
sed -i 's|application/vnd.openxmlformats-officedocument.presentationml.template.main+xml|application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml|g' 'unpacked/[Content_Types].xml'

# 4. Repack
python /mnt/skills/public/pptx/scripts/office/pack.py unpacked/ template_base.pptx
```

The resulting `template_base.pptx` loads cleanly in python-pptx and inherits all SHL master slides, theme colors, fonts, footer with logo, copyright, and slide numbers.

### Adding Slides + Deleting the Template's 55 Slides

The template ships with 55 example slides. To build a new deck:

1. Load `template_base.pptx`
2. **Capture the original 55 slides into a list before adding any new ones**
3. Add your new slides via `prs.slides.add_slide(prs.slide_layouts[N])` where N is the layout index
4. After all your slides are built, delete the original 55

```python
from pptx import Presentation

def delete_slide(prs, slide):
    """Remove a slide from the presentation cleanly."""
    sld_id_lst = prs.slides._sldIdLst
    for sid in sld_id_lst:
        rId = sid.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        if prs.part.related_part(rId) is slide.part:
            sld_id_lst.remove(sid)
            prs.part.drop_rel(rId)
            return

prs = Presentation('template_base.pptx')
original_slides = list(prs.slides)  # Capture BEFORE adding new ones

# ... build your new slides ...
new_slide = prs.slides.add_slide(prs.slide_layouts[0])

# At the end, delete the originals
for old in original_slides:
    delete_slide(prs, old)

prs.save('output.pptx')
```

Do NOT try to delete the template slides first and add new ones into an empty file - python-pptx needs the layouts referenced and can behave unpredictably if the relationship graph is broken mid-build.

### Layout Index Reference for python-pptx

The template's layouts (accessed as `prs.slide_layouts[N]`) map to these names:

| N | Name | Use For |
|---|------|---------|
| 0 | 1Cover v1 white | Cover slide with title, subtitle, date, presenter, hero image |
| 9 | 4Divider green | Section divider (green) |
| 10 | 4Divider grey | Section divider (grey) |
| 13 | 5Content multi bullets | Bullet-heavy content |
| 19 | 5Content clean right mesh | General content (most common - blank canvas with title placeholder + dot pattern) |
| 21 | 5Content 2 boxes | Two-column comparison cards |
| 22 | 5Content 3 boxes | Three-column cards |
| 23 | 5Content 4 boxes v1 | Four numbered cards |
| 25 | 5Content 6 boxes | Six-card grid |
| 35 | 9Thank you green | Closing thank-you slide |

Layout 19 is the workhorse for custom content. It provides a clean canvas with the SHL header dot pattern, footer, and a title placeholder (idx=50), letting you add custom shapes for cards, tables, callouts, etc.

### Setting the Slide Title

Different layouts use different placeholder indices for the title (0, 50, 57, or 61 in the SHL template). A robust title-setter handles all of them:

```python
def add_title(slide, text):
    """Set the slide title regardless of which placeholder index the layout uses."""
    for ph in slide.placeholders:
        if ph.placeholder_format.idx in (0, 50, 57, 61):
            tf = ph.text_frame
            tf.clear()
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            run = p.add_run()
            run.text = text
            run.font.name = "Arial Black"
            run.font.size = Pt(28)
            run.font.bold = True
            run.font.color.rgb = RGBColor(0x1B, 0x57, 0x00)
            return
```

The "Thank You" layout (35) does NOT auto-render the words "Thank you" at runtime even though they appear in the template editor. Set the title text explicitly.

### Multi-line Text in Cells and Text Frames

A common mistake: putting `\n` inside a single run's text and expecting separate lines.

**WRONG** - PowerPoint treats this as a soft break and centers/aligns it oddly with word wrap:
```python
run.text = "Cost per\nverification"  # Renders weirdly
```

**RIGHT** - split on `\n` and create separate paragraphs:
```python
def set_text(tf, text, size=14, bold=False, color=CHARCOAL, font="Arial",
             align=PP_ALIGN.LEFT, anchor=None):
    """Set text in a text frame, handling multi-line via separate paragraphs."""
    tf.clear()
    lines = text.split('\n')
    first_p = tf.paragraphs[0]
    first_p.alignment = align
    run = first_p.add_run()
    run.text = lines[0]
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    for line in lines[1:]:
        p = tf.add_paragraph()
        p.alignment = align
        p.space_before = Pt(0)
        run = p.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    if anchor is not None:
        tf.vertical_anchor = anchor
```

Always use this pattern (or equivalent) when you have multi-line headers like `"Avg/Day\n(All)"` or multi-line cell content.

### Forcing Table Row Heights

python-pptx's `table.rows[r].height` is treated as a *minimum* by PowerPoint and LibreOffice. Rows will grow to fit content + cell margins, often producing unwanted whitespace in header rows.

Two-part fix:

1. Set tight cell margins (top/bottom = 0.03-0.05 inches) inside table-builder helpers
2. Explicitly set row heights AFTER the table is built

```python
def force_table_row_heights(table, header_h_in, body_h_in):
    """Force specific row heights. Set this AFTER all cell content is added."""
    rows_list = list(table.rows)
    rows_list[0].height = Inches(header_h_in)
    for r in rows_list[1:]:
        r.height = Inches(body_h_in)
```

Typical values that work:
- Compact data table (e.g., hourly data, 20+ rows): `header_h_in=0.45, body_h_in=0.18`, body font Pt(9)
- Standard comparison table (3-5 rows): `header_h_in=0.50, body_h_in=0.75`
- Multi-line vendor-detail table: `header_h_in=0.45, body_h_in=1.10`

For dense data tables, also set body font to Pt(9) explicitly after creation:
```python
for r in range(1, num_rows):
    for c in range(num_cols):
        cell = table.cell(r, c)
        cell.margin_top = Inches(0.01)
        cell.margin_bottom = Inches(0.01)
        for para in cell.text_frame.paragraphs:
            for run in para.runs:
                run.font.size = Pt(9)
```

### SHL-Styled Table Helper

Reusable helper for green-header tables with alternating row backgrounds:

```python
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

DARK_GREEN = RGBColor(0x1B, 0x57, 0x00)
GREY_4     = RGBColor(0xF4, 0xF4, 0xF4)
CHARCOAL   = RGBColor(0x35, 0x35, 0x35)
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)

def add_table_styled(slide, left, top, width, height, rows, cols,
                     header_data, body_rows, body_align=PP_ALIGN.LEFT):
    """Create an SHL-styled table with green header + alternating row fills."""
    table_shape = slide.shapes.add_table(rows, cols, left, top, width, height)
    table = table_shape.table

    # Header row
    for c, txt in enumerate(header_data):
        cell = table.cell(0, c)
        cell.fill.solid()
        cell.fill.fore_color.rgb = DARK_GREEN
        cell.margin_left = Inches(0.08); cell.margin_right = Inches(0.08)
        cell.margin_top = Inches(0.04); cell.margin_bottom = Inches(0.04)
        set_text(cell.text_frame, txt, size=11, bold=True, color=WHITE,
                 font="Arial", align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    # Body rows with alternating fills
    for r, row_data in enumerate(body_rows, start=1):
        is_alt = (r % 2 == 0)
        for c, txt in enumerate(row_data):
            cell = table.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = GREY_4 if is_alt else WHITE
            cell.margin_left = Inches(0.08); cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.03); cell.margin_bottom = Inches(0.03)
            is_bold = (c == 0)  # First col bold for vendor/row labels
            set_text(cell.text_frame, str(txt), size=10, bold=is_bold,
                     color=CHARCOAL, font="Arial",
                     align=PP_ALIGN.LEFT if c == 0 else body_align,
                     anchor=MSO_ANCHOR.MIDDLE)
    return table
```

For body alignment: use `PP_ALIGN.CENTER` for numeric/short content, `PP_ALIGN.LEFT` for multi-line descriptive content. Center-aligned multi-line content produces staggered visual indent due to word-wrap interaction.

### SHL Card (Sharp Rectangle)

All cards must be sharp-edged rectangles per brand. Never use ROUNDED_RECTANGLE.

```python
from pptx.enum.shapes import MSO_SHAPE

def make_card(slide, left, top, width, height, fill=GREY_4,
              border=GREY_3, border_w=0.5):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = border
    shape.line.width = Pt(border_w)
    shape.shadow.inherit = False  # Suppress drop-shadow inherited from theme
    return shape
```

`shape.shadow.inherit = False` is important. Without it, cards inherit a subtle drop-shadow from the theme that conflicts with the flat SHL style.

### Numbered Badge

For numbered cards (e.g., 4-step process slides):

```python
def add_circle_badge(slide, left, top, diameter, text,
                     fill=BRIGHT_GREEN, text_color=WHITE, size=14, bold=True):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, left, top, diameter, diameter)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.fill.background()  # No outline
    shape.shadow.inherit = False
    tf = shape.text_frame
    tf.margin_left = Inches(0.02); tf.margin_right = Inches(0.02)
    tf.margin_top = Inches(0.02); tf.margin_bottom = Inches(0.02)
    set_text(tf, text, size=size, bold=bold, color=text_color,
             font="Arial Black", align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    return shape
```

### Visual QA Workflow

After save, always render to images and inspect each slide before delivering:

```bash
python /mnt/skills/public/pptx/scripts/office/soffice.py --headless --convert-to pdf output.pptx
pdftoppm -jpeg -r 100 output.pdf out_slide
# View out_slide-01.jpg, out_slide-02.jpg, etc.
```

LibreOffice's PDF render is reasonably faithful to PowerPoint's render but not identical. Things to specifically verify:
- Table row heights aren't overflowing the slide
- Multi-line headers stack correctly (not centered-then-wrapped)
- Icons/badges aren't covering text in cells
- Title doesn't wrap to a second line (shorten if it does)
- Footer copyright says current year

### Common Failure Modes Checklist

Before declaring a deck done:

1. **Title overflow** - if title wraps to 2 lines, shorten or drop subtitle text into the body area
2. **Table row 1 too tall** - apply `force_table_row_heights` with explicit header height
3. **Multi-line headers staggered** - confirm `set_text` uses paragraph-per-line, not `\n` in a single run
4. **Last table row cut off** - reduce body row height or font size; verify total table height + start position < 7.5"
5. **Center-aligned wrap weirdness** - left-align body cells when content is multi-line descriptive
6. **Embedded images bleeding off edge** - if using a layout's picture placeholder, check the layout's placeholder dimensions; some are intentionally edge-to-edge
7. **Drop shadows on cards** - set `shape.shadow.inherit = False` on every shape
8. **Wrong year in copyright** - footer is inherited from master; if year is stale, the master needs updating (or override per-slide if necessary)
9. **Apendix typo** - the source content may have it; do a final grep for common typos before delivery
10. **Mixed blue/green slides** - confirm all your content uses layouts in the green/grey range (0-36), never the blue range (37-49)
