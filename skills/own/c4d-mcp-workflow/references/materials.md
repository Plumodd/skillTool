# 材质

## 文档默认是 Redshift

`ping` 的 `render_engine` 决定新材质落在哪个节点空间。Redshift 文档里新建材质默认
是 **OpenPBR**（Material 偏好设置决定）。`create_entity` 的响应会说明实际拿到了哪个
空间和哪些端口。

## 建材质：优先用 create_entity 的 surface

```json
{"kind":"material","type":"Mmaterial","name":"M_Hero",
 "surface":{"color":[1.0,0.78,0.34],"metalness":1.0,"roughness":0.15}}
```

`surface` 支持的键（渲染器中立，写到实际渲染器读的图上）：

| 键 | 含义 |
|---|---|
| `color` | 基础色 |
| `roughness` | 0 光滑 .. 1 粗糙 |
| `metalness` | 金属度，金属用 1 |
| `ior` | 折射率，玻璃配合 transmission |
| `reflectance` | 反射率 |
| `transmission` | 透射，玻璃必备 |
| `emission_color` | 自发光颜色 |
| `emission_strength` | 自发光强度 |

只设颜色不做别的，会让所有材质看起来像同一个材质的不同色调——这是生成场景
看起来不对的最常见原因。玻璃要 transmission + ior，金属要 metalness 1 + 低 roughness。

空间里没有对应端口的键会**在响应里被点名**，不会静默丢弃。标准空间没有 metalness
（它改 bsdftype）、没有 transmission 标量、没有 emission strength。

其他参数：

- `params` 里 `2100` 是旧式颜色通道；`surface` 和它冲突时 `surface` 优先。
- `node_space='legacy'` 建出没有图的通道材质，只有 Standard 渲染器读。
- `material_type` 可选 `openpbr` / `standard` / `toon`；不传就用 Material 偏好。

## 改已有材质：set_material_surface

一次调用改外观，不用先 `list_graph_nodes` 再逐个 `set_graph_port`。
它写的是材质**自己的**节点空间，不是材质管理器当前显示的那个。

## 不要用旧式通道材质

Redshift 文档里 `c4d.BaseMaterial(c4d.Mmaterial)` 配 `MATERIAL_*` 旧通道会渲成灰色。
Python 的 `CreateDefaultGraph` 永远是 RS Standard（不是 OpenPBR），但能用。
Standard / Physical 渲染器下旧通道才是对的。

## 节点图

顺序：`get_graph_spaces`（看有哪些图、哪个是活动的）→ `list_graph_node_assets`
（合法的节点 id）→ `apply_node_material_graph` / `apply_xpresso_graph` →
`set_graph_port` / `remove_graph_node`。

- 节点 id 的拼写按空间而异：标准空间用短名（`color`、`roughness`），
  Redshift 用反向 DNS（`com.redshift3d.redshift4c4d.nodes.core.openpbrmaterial.base_color`），
  Xpresso 用数字。**从 `list_graph_nodes` 读，不要背。**
- 图描述里 `$type` 要带 `#` 前缀（`#~standardmaterial`），端口 key 用尾段形式
  （`#~base_color`），否则宿主会当成翻译后的 UI 标签。
- 节点只会被添加，不会被替换。要接到已有节点上，在 connection 里填那个节点的
  `node_id`，不要重新声明——重新声明会多出一个副本。
- `list_graph_nodes` 的 `include_values` 才带当前值和选项列表；不加读不到值。

## 着色器

`get_shader_tree` 给的是**平铺列表**，不是树：着色器接着色器是父节点参数里的一个
link，所以 `children` 通常是空的，通道归属也看不到。要看某个着色器在哪个通道，
读材质自己的通道参数：`8000` = 颜色，`8002` = 亮度。

把着色器放进通道：先用材质当 parent 建着色器，再 `set_parameters` 把材质参数的
通道 DescID 指向那个着色器 handle。

## 指派材质到对象

`create_entity` 建对象时传 `material` 字段会顺手加贴图标签。手工加：

```python
tag = c4d.TextureTag()
tag.SetMaterial(material)
tag[c4d.TEXTURETAG_PROJECTION] = c4d.TEXTURETAG_PROJECTION_UVW
obj.InsertTag(tag)
```

## 资产库材质

`search_assets` 的 `asset_type='material'` 找现成表面材质，比自己拼节点可靠。
非场景资产（贴图、IES）不会被 `insert_asset` 插入，用 `search_assets` 返回的
`url` 当文件参数。
