"""Display immutable merchant quotes without instantiating lobby trade handlers."""
from ue_input.author_input import function, MATH, SYSTEM

COLS, ROWS, STEP = 10, 6, 60
SLOTS = range(COLS * ROWS)
WIDGET = "/Script/UMG.Widget"
IMAGE = "/Script/UMG.Image"
SLATE = "/Script/UMG.SlateBlueprintLibrary"
LAYOUT = "/Script/UMG.WidgetLayoutLibrary"
SLOT = "/Script/UMG.CanvasPanelSlot"
ARRAYS = "KismetArrayLibrary"
STRINGS = "KismetStringLibrary"
ROOT = "/Game/DungeonCrawler/UI/Resources/"
ART = {
    "SaleBackground": ROOT + "Lobby/Merchant_DealTable_BG_01",
    "SaleFrame": ROOT + "Lobby/Merchant_DealTable_SellInvenFrame",
    "SaleClear": ROOT + "Common/Common_Btn_Round_M",
    "SaleDeal": ROOT + "Common/Common_Btn_L",
    "SaleRule": ROOT + "Common/Common_DLine_Deco_01",
    "SaleTopDots": ROOT + "Common/Dline_Dots",
    "SaleBottomDots": ROOT + "Common/Dline_Dots",
    "SaleCoin": "/Game/DungeonCrawler/Item/Misc/Currency/Gold/Icon/Item_Icon_GoldCoin",
}


def layout(u, body, add, fill, box, button, label):
    vis = u.SlateVisibility
    paper = (.84, .64, .44, 1)
    muted = (.49, .45, .40, 1)
    gold = (1, .67, .09, 1)
    dark = (.003, .002, .002, 1)

    def native(name, rect, parent=body):
        return add(u.Image, name, parent, rect, variable=True, visibility=vis.COLLAPSED)

    native("SaleFrame", (30, 29, 612, 372))
    grid = add(u.CanvasPanel, "SaleGrid", body, (36, 35, 600, 360),
               variable=True, visibility=vis.SELF_HIT_TEST_INVISIBLE)
    fill(box(grid, "GridBase", None, (.076, .068, .062, 1)))
    for i in SLOTS:
        rect = (i % COLS * STEP + 1, i // COLS * STEP + 1, STEP - 2, STEP - 2)
        box(grid, f"Cell{i}", rect, dark)
        native(f"EmptySlot{i}", rect, grid)
    # One composite per quote, independent of its anchor cell. Stretching the
    # button with its image makes every part of a multi-cell item retractable.
    for i in SLOTS:
        tile = add(u.CanvasPanel, f"SaleTile{i}", grid, (0, 0, 58, 58), variable=True,
                   visibility=vis.COLLAPSED)
        fill(box(tile, f"SaleQuality{i}", None, muted, variable=True))
        inner = fill(box(tile, f"SaleInset{i}", None, (.001, .001, .002, .94)))
        inner.slot.set_offsets(u.Margin(2, 2, 2, 2))
        icon = fill(native(f"SaleIcon{i}", None, tile))
        icon.slot.set_offsets(u.Margin(3, 3, 3, 3))
        count = label(tile, f"SaleCount{i}", (0, 0, 54, 25), "", 14, gold, dynamic=True)
        count.slot.set_anchors(u.Anchors(u.Vector2D(1, 1), u.Vector2D(1, 1)))
        count.slot.set_alignment(u.Vector2D(1, 1))
        count.slot.set_position(u.Vector2D(-4, -2))
        count.set_editor_property("justification", u.TextJustify.RIGHT)
        fill(button(tile, f"Remove{i+1}", None))

    label(body, "LedgerHelp", (16, 410, 640, 33), "将鼠标移到物品上查看报价，点击可撤回", 16, muted)
    native("SaleClear", (220, 451, 232, 53))
    label(body, "ClearText", (220, 461, 232, 37), "全部撤回", 17, paper)
    button(body, "ClearList", (220, 451, 232, 53))
    native("SaleRule", (2, 515, 668, 16))
    hint = label(body, "MarketHint", (6, 532, 660, 55), "", 14, paper, dynamic=True)
    hint.set_auto_wrap_text(True)
    label(body, "SumLabel", (36, 587, 600, 38), "预计获得", 18, muted)
    native("SaleTopDots", (36, 631, 600, 5))
    native("SaleCoin", (225, 644, 58, 58))
    label(body, "MarketTotal", (295, 654, 340, 46), "", 22, gold, dynamic=True, left=True)
    native("SaleBottomDots", (36, 710, 600, 5))
    native("SaleDeal", (172, 732, 328, 94))
    label(body, "DealLabel", (172, 757, 328, 48), "达成交易", 24, paper)
    button(body, "SellConfirm", (172, 732, 328, 94))


def _load(g, edge, path):
    obj = g.value(SYSTEM, "MakeSoftObjectPath", PathString=path)
    soft = g.value(SYSTEM, "Conv_SoftObjPathToSoftObjRef", SoftObjectPath=obj)
    node = g.call(SYSTEM, "LoadAsset_Blocking", Asset=soft)
    loaded = node, "ReturnValue"
    ok, missing = g.branch(g.after(edge, node), g.valid(loaded))
    return ok, missing, loaded


def _image(g, edge, target, texture):
    edge = g.run(edge, IMAGE, "SetBrushResourceObject", self=target, ResourceObject=texture)
    return g.run(edge, WIDGET, "SetVisibility", self=target, InVisibility="HitTestInvisible")


def artwork(g, edge):
    ready, edge = g.branch(edge, g.get("RglMarketArtReady"))
    for names, path in [*(([name], path) for name, path in ART.items()),
                        ([f"EmptySlot{i}" for i in SLOTS], ROOT + "Common/Common_ItemSlot_BG_Empty")]:
        ok, missing, texture = _load(g, edge, path + "." + path.rsplit("/", 1)[1])
        for name in names:
            ok = _image(g, ok, g.get(name), texture)
        edge = g.join(ok, missing)
    return g.join(ready, g.set(edge, "RglMarketArtReady", "true"))


def drop_cell(g, edge):
    # Slate's absolute-to-local conversion includes viewport DPI, letterboxing
    # and the merchant panel's scale. Outside the grid use first-fit placement.
    edge = g.set(edge, "RglMarketDropCell", "-1")
    cursor = g.call(LAYOUT, "GetMousePositionOnPlatform")
    args = dict(Geometry=g.value(WIDGET, "GetCachedGeometry", self=g.get("SaleGrid")),
                AbsoluteCoordinate=(cursor, "ReturnValue"))
    edge, outside = g.branch(g.after(edge, cursor), g.value(SLATE, "IsUnderLocation", **args))
    local = g.call(MATH, "BreakVector2D", InVec=g.value(SLATE, "AbsoluteToLocal", **args))
    x, y = (g.value(MATH, "FFloor", A=g.value(MATH, "Divide_DoubleDouble", A=(local, k), B=str(STEP)))
            for k in ("X", "Y"))
    edge, right = g.branch(edge, g.value(MATH, "Less_IntInt", A=x, B=str(COLS)))
    edge, bottom = g.branch(edge, g.value(MATH, "Less_IntInt", A=y, B=str(ROWS)))
    cell = g.value(MATH, "Add_IntInt", A=x, B=g.value(MATH, "Multiply_IntInt", A=y, B=str(COLS)))
    return g.join(g.set(edge, "RglMarketDropCell", cell), outside, right, bottom)


def define_tile(u, bp):
    lib = u.BlueprintEditorLibrary
    ref = lib.get_object_reference_type
    g = function(bp, "RglMarketPaintTile", QuoteIndex=lib.get_basic_type_by_name("int"),
                 TilePanel=ref(u.CanvasPanel), QualityBand=ref(u.Border), ItemImage=ref(u.Image),
                 AmountLabel=ref(u.TextBlock), RemoveButton=ref(u.Button))
    entry = g.entry()
    def arg(name):
        return entry[0], name

    tile = arg("TilePanel")
    data = g.get("RglMarketTiles")
    edge = g.run(entry, WIDGET, "SetVisibility", self=tile, InVisibility="Collapsed")
    edge, _ = g.branch(edge, g.value(MATH, "Less_IntInt", A=arg("QuoteIndex"),
                                    B=g.value(ARRAYS, "Array_Length", TargetArray=data)))
    row = g.call(ARRAYS, "Array_Get", TargetArray=data, Index=arg("QuoteIndex")), "Item"
    parts = g.value(STRINGS, "ParseIntoArray", SourceString=row, Delimiter="|", CullEmptyStrings="false")
    edge, _ = g.branch(edge, g.integer(g.value(ARRAYS, "Array_Length", TargetArray=parts), "7"))

    def field(index):
        return g.call(ARRAYS, "Array_Get", TargetArray=parts, Index=str(index)), "Item"

    def math(op, a, b):
        return g.value(MATH, op + "_IntInt", A=a, B=b)

    def vector(a, b, offset):
        def pixel(value):
            px = math("Add", math("Multiply", value, str(STEP)), offset)
            return g.value(MATH, "Conv_IntToDouble", InInt=px)
        return g.value(MATH, "MakeVector2D", X=pixel(a), Y=pixel(b))

    def text(s):
        return g.value("KismetTextLibrary", "Conv_StringToText", InString=s)

    cell, width, height, quality = (g.value(STRINGS, "Conv_StringToInt", InString=field(i)) for i in range(4))
    x, y = math("Percent", cell, str(COLS)), math("Divide", cell, str(COLS))
    slot = g.value(LAYOUT, "SlotAsCanvasSlot", Widget=tile)
    edge = g.run(edge, SLOT, "SetPosition", self=slot, InPosition=vector(x, y, "1"))
    edge = g.run(edge, SLOT, "SetSize", self=slot, InSize=vector(width, height, "-2"))
    edge = g.run(edge, WIDGET, "SetToolTipText", self=arg("RemoveButton"), InToolTipText=text(field(6)))
    # Linear RGB, indexed by the native item grade (Poor..Artifact).
    palette = ((.22,.21,.19), (.69,.68,.65), (.07,.53,.09), (.035,.25,.85),
               (.48,.08,.84), (1,.35,.028), (1,.77,.16), (.88,.08,.03))
    colors = []
    for i, (r, green, b) in enumerate(palette, 1):
        match, edge = g.branch(edge, g.integer(quality, str(i)))
        colors.append(g.run(match, "/Script/UMG.Border", "SetBrushColor", self=arg("QualityBand"),
                            InBrushColor=f"(R={r},G={green},B={b},A=1)"))
    neutral = g.run(edge, "/Script/UMG.Border", "SetBrushColor", self=arg("QualityBand"),
                    InBrushColor="(R=0.26,G=0.24,B=0.20,A=1)")
    edge = g.join(*colors, neutral)
    icon = arg("ItemImage")
    edge = g.run(edge, WIDGET, "SetVisibility", self=icon, InVisibility="Collapsed")
    ok, missing, texture = _load(g, edge, field(4))
    ok = _image(g, ok, icon, texture)
    single, stack = g.branch(ok, g.value(STRINGS, "EqualEqual_StrStr", A=field(5), B="1"))
    def count(flow, value):
        return g.run(flow, "/Script/UMG.TextBlock", "SetText", self=arg("AmountLabel"), InText=text(value))
    edge = g.join(count(single, ""), count(stack, field(5)), count(missing, "?"))
    g.run(edge, WIDGET, "SetVisibility", self=tile, InVisibility="SelfHitTestInvisible")


def paint(g, bp, edge):
    api = g.library.generated_class(bp).get_path_name()
    for i in SLOTS:
        edge = g.run(edge, api, "RglMarketPaintTile", QuoteIndex=str(i), TilePanel=g.get(f"SaleTile{i}"),
                     QualityBand=g.get(f"SaleQuality{i}"), ItemImage=g.get(f"SaleIcon{i}"),
                     AmountLabel=g.get(f"SaleCount{i}"), RemoveButton=g.get(f"Remove{i+1}"))
    return edge
