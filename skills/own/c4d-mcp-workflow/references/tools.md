# Cinema 4D MCP 工具全表

来源：运行中实例的 `tools/list`（含完整 inputSchema）+ 插件自带 `tool_descriptions.reference.yaml`（分组）。工具数 68。

## 分组索引

- **animation** (4)：list_animation_tracks, get_keyframes, remove_keyframe, remove_animation_track
- **assets** (2)：search_assets, insert_asset
- **document** (10)：reset_scene, set_document_settings, get_document_settings, merge_scene_file, save_document, open_document, new_document, list_documents, set_active_document, close_document
- **entities** (8)：list_entities, get_entity_description, get_parameters, set_parameters, get_shader_tree, create_entity, remove_entity, set_keyframe
- **hierarchy** (2)：move_in_hierarchy, clone_entity
- **layers** (5)：list_layers, create_layer, set_entity_layer, get_entity_layer, set_layer_flags
- **modeling** (4)：send_modeling_command, get_mesh, set_mesh, set_mesh_selection
- **mograph** (1)：list_mograph_clones
- **node_graphs** (8)：list_graph_nodes, list_graph_node_assets, get_graph_spaces, apply_node_material_graph, apply_xpresso_graph, set_material_surface, set_graph_port, remove_graph_node
- **rendering** (8)：start_render, render_to_file_blocking, start_queued_render, stop_render, remove_queued_render, get_render_status, render_preview_image, capture_viewport
- **selection** (2)：get_selection, set_selection
- **shot_setup** (3)：create_render_data, create_take, set_take_override
- **system** (6)：ping, exec_python, call_command, list_plugins, undo, run_batch
- **transforms** (2)：set_transform, get_transform
- **user_data** (3)：add_user_data, list_user_data, remove_user_data

## ping

- 分组：system
- 标题：Ping

Check adapter connectivity - protocol/Cinema 4D/plugin versions, session_id, uptime_seconds. A changed session_id means the plugin restarted and your handles are stale; the same one means only the connection dropped.

## start_render

- 分组：rendering
- 标题：Start Render

Render and return immediately — Cinema 4D stays usable and this adapter keeps answering. The default way to render; prefer it over render_to_file_blocking unless the file must exist when the call returns. Renders a snapshot taken when you call, so later edits cannot change the frame, and the scene's settings and playhead are left alone. Writes one file — `output_path`, else the RenderData's save settings. `to_picture_viewer` renders into the Picture Viewer instead, where a person can look at it and, with `frames` {start, end}, scrub a sequence. For a numbered sequence on disk use start_queued_render. Poll get_render_status. One at a time; stop_render cancels.

参数：

- `frame` : integer
  - frame to render; default current
- `output_path` : string
  - where to write; format from the extension (.png/.jpg/.tif/.bmp/.exr/.psd), unrecognized -> '.png' appended
- `overwrite` : boolean (default=false)
  - replace the file if one is already at that path
- `to_picture_viewer` : boolean (default=false)
  - render into Cinema 4D's Picture Viewer instead of to a file, where the user can look at it and scrub a sequence. Required for `frames`
- `frames` : object
  - {start, end} to render a sequence rather than one frame; needs to_picture_viewer, which is what holds the frames

## render_to_file_blocking

- 分组：rendering
- 标题：Render To File Blocking

Render synchronously, **freezing Cinema 4D's UI and this adapter for the whole render**. **Refused by default** — the refusal says how to insist; prefer start_render unless the file must exist when the call returns. Writes one file — `output_path`, else the RenderData's save settings. Past the timeout the render carries on, so do not retry — stop_render or the user pressing Escape ends it.

参数：

- `frame` : integer
  - frame to render; default current
- `output_path` : string
  - where to write; format from the extension (.png/.jpg/.tif/.bmp/.exr/.psd), unrecognized -> '.png' appended
- `overwrite` : boolean (default=false)
  - replace the file if one is already at that path
- `timeout_seconds` : number
  - wait this long instead of the default 30s; Cinema 4D is frozen throughout, and your client's own timeout also applies - the shorter wins

## start_queued_render

- 分组：rendering
- 标题：Start Queued Render

Saves the scene to `scene_path` and hands that copy to Cinema 4D's Render Queue — returns at once, Cinema 4D stays usable, the job can run for days. It renders that snapshot with the document's active render settings (create_render_data activates what it creates), so later edits cannot disturb it. Images land where the render settings' Save path points, named after it, not beside `scene_path` — `output_directory` in the response says where. An existing scene_path needs `overwrite`. The queue works from the top and does not skip finished or errored entries, so a job behind one waits — `jobs_ahead` says how many. Poll get_render_status; stop_render cancels.

参数：

- `scene_path` : string (required)
  - where to save the .c4d the queue renders; the render settings' Save path decides where the images land
- `overwrite` : boolean (default=false)
  - replace the file if one is already at that path

## stop_render

- 分组：rendering
- 标题：Stop Render

Stop whatever is rendering — a start_render job, the Render Queue, a blocking render, or all of them; the response says which was running. A queue job stays in the queue marked stopped (or error, if its render had already ended) and written frames stay on disk — clear it with remove_queued_render or it blocks the queue.

## remove_queued_render

- 分组：rendering
- 标题：Remove Queued Render

Clear jobs out of Cinema 4D's Render Queue: with no argument every finished, errored or stopped job; `scene_path` names one and can cancel it even while queued. A rendering job needs stop_render first, and nothing is removed while the queue runs. It clears the queue entry only: the scene file and every rendered frame stay on disk.

参数：

- `scene_path` : string
  - one job to remove; omitted, every finished/errored/stopped job goes

## get_render_status

- 分组：rendering
- 标题：Get Render Status

Whether a render is running in this Cinema 4D, the state of a start_render job (`threaded_render`: state, pass_progress, file_written), and what the Render Queue is doing — per job: queued/rendering/finished/error/stopped, plus how many files it has written and the newest few. Sees a render started in the application; never blocks. Cannot see a blocking render, which holds the thread this answers from.

## render_preview_image

- 分组：rendering
- 标题：Render Preview Image

Preview render of the scene, returned inline as an image. Renders on its own thread: the first call starts it and returns at once, Cinema 4D stays usable, and calling again collects the image — or reports `pass_progress` while it works. stop_render cancels. Shares the one render slot with start_render, so it is refused as busy while a start_render job runs. `renderer` picks what draws it: hardware (default) is the viewport's OpenGL renderer — fastest, but scene lighting, sky/environment and most shader behaviour are approximated or ignored, so it cannot answer "does my lighting look right"; standard is the real renderer and can; redshift is what the document itself renders with, and the only one that answers "what will this look like rendered" - fully so with `quality: final`, which keeps the document's own settings. Shows the scene only - none of the editor's grid, handles or gizmos; splines and particles are scene content and do appear. Use capture_viewport to see the editor instead, start_render to write a final-quality file; Cinema 4D's own Render View button is call_command 12163.

参数：

- `renderer` : string (default="hardware", enum=["hardware", "standard", "redshift"])
  - hardware = fast OpenGL approximation; standard = the real renderer; redshift = what the document actually renders with
- `quality` : string (default="preview", enum=["preview", "final"])
  - preview = quick settings (redshift: few samples, one GI bounce, denoised); final = the document's own render settings, the real picture
- `width` : integer (default=640)
- `height` : integer (default=360)

## capture_viewport

- 分组：rendering
- 标题：Capture Viewport

The editor view as the user sees it, returned inline as an image: the grid, axes, handles, HUD text and object gizmos that render_preview_image leaves out. Use it to check what someone is looking at, or to verify a helper object that renders nothing. The scene is evaluated in full first, so on a heavy one this takes minutes, needs `timeout_seconds`, and freezes Cinema 4D throughout; stop_render or the user pressing Escape ends it.

参数：

- `width` : integer (default=640)
- `height` : integer (default=360)
- `timeout_seconds` : number
  - wait this long instead of the default 30s; Cinema 4D is frozen throughout, and your client's own timeout also applies - the shorter wins

## reset_scene

- 分组：document
- 标题：Reset Scene

Replace the active document with an empty one. Other open documents are left alone. This does not clear the document in place - it is a new one, so every handle you hold stops resolving and the name and path are reset. A modified document is refused unless you pass force.

参数：

- `confirm` : boolean (required)
  - must be true; guards against accidental calls
- `force` : boolean (default=false)
  - discard the active document's unsaved changes; without it a modified document is refused, as in close_document

## exec_python

- 分组：system
- 标题：Execute Python

Run arbitrary Python on the C4D main thread. Gated by a preference; the refusal names it — relay that to the user, as nothing else here runs code. Audit-logged with its code body. In the namespace: c4d, doc, resolve(handle) and handle_for(node) — the same handle model the typed tools use. Resolve a handle rather than doc.SearchObject(name), which silently returns the first of several same-named objects. c4d.StopAllThreads() is called for you; the undo block is not — pass undo=true *and* call add_undo_change(node) before each change, since the flag alone records nothing. Without both, the change cannot be undone and the user's next Ctrl-Z reverts whatever they did before this call. Always pass bc=c4d.BaseContainer() to SendModelingCommand — the parameter is optional in the signature and omitting it crashes Cinema 4D. GeClipMap.EnumerateFonts hands back views into the container it returned - keep that alive while you use them, or SetFont hangs Cinema 4D. c4d.VertexColorTag(count) is per-point whatever the docs say, and SetPolygon on a per-point tag corrupts memory - Cinema 4D dies on a *later* call, so the crash looks unrelated. Insert the tag, then SetPerPointMode(False), then take…

参数：

- `code` : string (required)
  - Python source executed on the C4D main thread
- `max_iterations` : integer
  - loop iteration budget for the submitted code; a runaway loop is raised as an error instead of freezing Cinema 4D. Default 10,000,000 - honest loops never reach it, an empty infinite loop hits it in under a second. 0 removes the limit
- `undo` : boolean (default=false)
  - enable the undo block. It opens at the first add_undo_change(node) / add_undo_delete(node) - call those *before* you change or remove the node - or add_undo_create(node), which takes a node either side of InsertObject. The flag on its own records nothing
- `timeout_seconds` : number
  - wait this long instead of the default 30s; Cinema 4D is frozen throughout, and your client's own timeout also applies - the shorter wins

## call_command

- 分组：system
- 标题：Call Command

Invoke a built-in Cinema 4D command by plugin id. Most act on the current selection or editor mode, so set that up first; a command that is not currently available errors instead of quietly doing nothing. Commands that open a manager or a dialog are the risky ones here — a command runs nested inside the message dispatch this adapter is answering from, and one that waits for a click leaves Cinema 4D unable to answer anything. Prefer a typed tool where one exists.

参数：

- `command_id` : integer (required)
  - C4D plugin/command id, e.g. from CommandData
- `doc_undo` : boolean (default=true)

## search_assets

- 分组：assets
- 标题：Search Assets

Search Cinema 4D's asset library — ~17k entries. Prefer fetching a production-grade asset over building one. `semantic` ranks by meaning ('somewhere to sit' finds chairs); a phrase beats a word. Otherwise every word of `query` must appear in an asset's name, keywords or category, so each extra word narrows. `asset_type` is the biggest lever on quality: 'model' gives furniture, 'material' surfaces. An unknown category or keyword is refused naming the closest real one. Returns ids for insert_asset, plus `ranking` saying which engine ran.

参数：

- `query` : string
  - what to look for. With semantic=true, a description ranked by meaning - a phrase beats a word ('a red leather armchair'). Otherwise every word must appear in the name, keywords or category
- `semantic` : boolean (default=false)
  - rank by meaning, not words - finds a chair from 'somewhere to sit'. Wants a phrase; a made-up word matches nothing. Falls back to keyword matching, and says so, where unavailable
- `asset_type` : string (enum=["model", "scene", "material", "media"])
  - model = an object to place, scene = a whole .c4d, material, media = a bitmap. The biggest lever on result quality - one query gives furniture under 'model', surfaces under 'material'
- `category` : string
  - case-insensitive substring of the asset's category, e.g. 'Trees', 'Metal', 'Food'. Narrows whichever search ran
- `keywords` : array
  - keep only assets tagged with all of these library keywords - 'Redshift' or 'Standard Renderer' for assets built for that engine, or a pack name a user curated. An untagged asset is dropped, so absence means unlabelled rather than unsuitable
- `limit` : integer (default=50)

## insert_asset

- 分组：assets
- 标题：Insert Asset

Insert a scene asset from the library into the active document, with its materials. Returns handles for everything it brought in. Non-scene assets (textures, IES profiles) are not inserted — use their `url` from search_assets as a file parameter instead. Cinema 4D's UI is held while it downloads and imports.

参数：

- `asset_id` : string (required)
  - from search_assets
- `parent` : object
  - insert the asset's objects under this one, keeping world position

## list_plugins

- 分组：system
- 标题：List Plugins

Enumerate loaded Cinema 4D plugins - ~3500 on a stock install, so narrow with `kind` and/or `filter`; the response carries `total` and says when it truncated.

参数：

- `kind` : string (enum=["bitmapfilter", "bitmaploader", "bitmapsaver", "command", "coremessage", "ctrack", "customdatatype", "customgui", "description", "falloff", "fieldlayer", "library", "managerinformation", "material", "node", "object", "prefs", "resourcedatatype", "scenehook", "sceneloader", "scenesaver", "shader", "snap", "tag", "tool", "videopost", "vmaptransfer"])
  - plugin category
- `filter` : string
  - case-insensitive substring of the plugin name

## undo

- 分组：system
- 标题：Undo

Step the document's undo stack back. The response echoes what you asked for, not how much was undone: Cinema 4D reports success even when the stack is already empty, so undoing past the beginning is harmless but indistinguishable from undoing real work. Read the scene back if you need to know.

参数：

- `count` : integer (default=1)

## run_batch

- 分组：system
- 标题：Run Batch

Run several operations as one undo group — the whole run unwinds with a single undo, not one per operation. It is grouped, not atomic: on a failure the operations before it stay applied (undo once to unwind them) and the ones after it are not attempted, so `results` can be shorter than what you sent. Each entry reports its own status. The whole run is one hold on Cinema 4D's main thread, so a hundred slow operations is one long freeze.

参数：

- `operations` : array (required)
  - [{command, params}] run as one undo group, in order
- `stop_on_error` : boolean (default=true)

## list_entities

- 分组：entities
- 标题：List Entities

Enumerate scene entities of one kind (object, tag, material, ...). Pass the whole handle on: names are not unique and its id says which. Objects come depth-first in Object Manager order; each handle's `path` names its ancestors. kind='material' reports each material's `node_space` (null for a channel material); kind='render_data' reports `render_engine`, `resolution` and which is `active`.

参数：

- `kind` : string (required, enum=["object", "tag", "material", "shader", "render_data", "take", "video_post", "layer"])
- `parent` : object
  - scope the listing to a subtree/owner
- `include_spatial` : boolean (default=false)
  - kind='object' only: add world position/rotation/scale - not the parent-relative values get_transform and set_transform use by default - and a world bounding box (min/max/size/center) covering each object and its children. Use it to place things relative to ea…

## get_entity_description

- 分组：entities
- 标题：Get Entity Description

Every parameter an entity has, with its name and current value. Start here on an unfamiliar entity: these param_ids are what set_parameters, get_parameters and set_keyframe all take. Non-leaf entries (groups, buttons, separators) report value: null. `include_raw_container` adds the stored container, which holds ids the description lacks.

参数：

- `handle` : object (required)
- `include_raw_container` : boolean (default=false)
  - also return the raw BaseContainer behind the description

## get_parameters

- 分组：entities
- 标题：Get Parameters

Read parameters by id. An unknown id is an error, not a null - a phantom value reads exactly like a real one.

参数：

- `handle` : object (required)
- `ids` : array (required)
  - param_ids from get_entity_description
- `names` : boolean (default=false)
  - also return each id's label as its Attribute Manager group path

## set_parameters

- 分组：entities
- 标题：Set Parameters

A font-valued parameter (a Text object's Font) takes the family and style the Attribute Manager shows ('Arial', 'Arial Bold' — the style is whatever that install calls it), or the font's own PostScript name; a refusal lists the family's faces, and each one it prints is accepted. Where two installed faces share a name, append ' #2' to pick the second. Write one or more parameter values on an entity as one undo step. Every id is checked against the entity's description first, so a bad one fails the call instead of being stored where nothing will read it. Python-bearing types (Python tag/generator/effector/field) are separately gated; the refusal names the preference to enable.

参数：

- `handle` : object (required)
- `values` : object (required)
  - id -> new value. Dot-separated DescID from get_entity_description, e.g. '1100' or '903.1000' (sub-channel: 1000/1001/1002 = X/Y/Z). Vectors: {x,y,z} or [x,y,z]; a rotation: {heading,pitch,bank} in radians; links (tag target, channel shader): a handle dict.

## get_shader_tree

- 分组：entities
- 标题：Get Shader Tree

List the shaders a material owns - a flat list, not a tree: a shader feeding another is a *link* in the parent's parameter, so `children` is normally empty and channel assignment is not shown. Read the material's own channel parameters with get_parameters to see which shader is in which channel (8000 = colour, 8002 = luminance).

参数：

- `handle` : object (required)
  - material or shader handle

## create_entity

- 分组：entities
- 标题：Create Entity

Create an object, tag, material, shader or video post, with parent, initial parameters and position. Aim a camera or light with a Target Expression tag (kind=tag, type=Ttargetexpression, param 1001 = the target's handle) rather than computing rotation. A shader goes in a channel by creating it with the material as parent, then set_parameters on the material: channel DescID (8000 = colour) -> the shader handle. A new material matches the document's renderer. Describe how it should look with `surface` — color, roughness, metalness, ior, reflectance, transmission, emission_color, emission_strength — written onto the graph the renderer reads. Use it rather than setting only a colour: a scene whose materials differ only in base colour renders as one material in several tints, the most common way a generated scene looks wrong. Glass wants transmission + ior, metal wants metalness 1 and low roughness. params (2100) sets the legacy colour channel; `surface` wins where both name the same port, and other legacy channels are reported rather than translated. node_space='legacy' makes a channel material with no graph, which only the Standard renderer reads. Lights, cameras, environments and sk…

参数：

- `kind` : string (required, enum=["object", "tag", "material", "shader", "video_post"])
- `type` : string (required)
  - C4D type id or symbolic name, e.g. 'Ocube'
- `parent` : object
  - an object's parent, a tag's or shader's owner, or the render_data for a video post (default: the active one)
- `name` : string
- `params` : object
  - initial id -> value. Dot-separated DescID from get_entity_description, e.g. '1100' or '903.1000' (sub-channel: 1000/1001/1002 = X/Y/Z). Vectors: {x,y,z} or [x,y,z]; a rotation: {heading,pitch,bank} in radians; links (tag target, channel shader): a handle dict.
- `position` : array
  - [x,y,z], local (relative to the parent); a convenience, not a param id
- `node_space` : string
  - material only: 'legacy' (channel material, no graph), 'standard'/'redshift', or a space id. Default follows the document's renderer; the response says which it got
- `material_type` : string (enum=["openpbr", "standard", "toon"])
  - Current Cinema 4D Material preference: openpbr. Omit material_type to use this preference.
- `surface` : object
  - material only: material shading, in renderer-neutral terms, written onto the graph the renderer actually reads: color, roughness (0 smooth..1 rough), metalness, ior, reflectance, transmission, emission_color, emission_strength. Beats setting one legacy channe…
- `container_slot` : string
  - not implemented; passing it errors. See the tool description
- `material` : object
  - also add a Texture tag assigning this material

## remove_entity

- 分组：entities
- 标题：Remove Entity

Delete a resolved entity as one undo step.

参数：

- `handle` : object (required)

## set_keyframe

- 分组：entities
- 标题：Set Keyframe

Create or update a single keyframe. Keys one channel: pass a sub-channel id, not a whole vector.

参数：

- `handle` : object (required)
- `param_id` : string (required)
  - channel to animate. Dot-separated DescID from get_entity_description, e.g. '1100' or '903.1000' (sub-channel: 1000/1001/1002 = X/Y/Z).
- `value` : ['number', 'integer', 'string', 'boolean', 'object', 'array'] (required)
  - numeric channels. A cycle or integer channel (a visibility dot) is stored as an integer and stepped
- `frame` : integer
  - default: current frame
- `interpolation` : string (enum=["spline", "linear", "step"])
  - toward the next key; spline eases in and out. Omitted: the document's default key, currently spline

## set_document_settings

- 分组：document
- 标题：Set Document Settings

Write document settings — fps, frame range, current frame, active camera/take. Cinema 4D does not make these undoable: a following `undo` consumes a step and leaves the settings as written, so restore them by calling this again rather than by stepping back. Changing fps rescales the frame range, and the response reports the rescaled values.

参数：

- `fps` : number
- `frame_range` : object
  - {start, end}
- `current_frame` : integer
- `active_camera` : object
- `active_take` : object

## get_document_settings

- 分组：document
- 标题：Get Document Settings

Read document settings — fps, frame range, current frame, active camera/take, resolution, and `render_engine` {id, name, key} (`key` "redshift"/"standard"/… is what create_render_data takes; a third-party engine reports its id, key null). `viewport_camera` gives the position/rotation the render view looks from even when `active_camera` is null (a fresh document is on the editor camera, not a scene object) — create a camera there to keep the framing.

## merge_scene_file

- 分组：document
- 标题：Merge Scene File

Merge an external file (abc/fbx/obj/c4d/usd/gltf/...) into the active document. Objects, materials and layers come across; takes, render settings and the document's fps and frame range do not; open_document brings those. Cinema 4D's UI is held while the file imports.

参数：

- `path` : string (required)

## save_document

- 分组：document
- 标题：Save Document

Save the active document to disk. Not undoable. Saving back over the file it came from is fine; writing over any other existing file needs `overwrite`.

参数：

- `path` : string
  - where to write; defaults to where the document was last saved, so it is required for one that never has been
- `overwrite` : boolean (default=false)
  - replace the file if one is already at that path

## open_document

- 分组：document
- 标题：Open Document

Open a scene file as a new document in Cinema 4D's document list. Not undoable. Activating it invalidates every handle you hold - handles are per-document.

参数：

- `path` : string (required)
- `activate` : boolean (default=true)

## new_document

- 分组：document
- 标题：New Document

Insert a fresh, empty document and optionally switch focus to it. Switching invalidates every handle you hold - handles are per-document.

参数：

- `activate` : boolean (default=true)
  - false keeps focus where it is - except when Cinema 4D reclaims the previously active document, which it does to an empty untitled one; the response says which happened

## list_documents

- 分组：document
- 标题：List Documents

List the open documents with the index the other document tools take.

## set_active_document

- 分组：document
- 标题：Set Active Document

Switch which open document is active. This invalidates every handle you hold - handles are per-document.

参数：

- `index` : integer
  - which document: index from list_documents, or its name
- `name` : string
  - which document: index from list_documents, or its name

## close_document

- 分组：document
- 标题：Close Document

Close an open document. Refuses a document with unsaved changes unless `force` is set. Not undoable.

参数：

- `index` : integer
  - which document: index from list_documents, or its name
- `name` : string
  - which document: index from list_documents, or its name
- `force` : boolean
  - discard unsaved changes; without it a modified document is refused

## create_render_data

- 分组：shot_setup
- 标题：Create Render Data

Create or update a RenderData block - resolution, renderer, fps, frame range. Matched by name, so passing the active setting's name edits the settings the next render will use. `fps` is the *document's* frame rate and changes it for the whole project, not just this block: Cinema 4D keeps a RenderData's own frame rate mirroring the document's and ignores a direct write to it, so there is no per-setting frame rate to set.

参数：

- `name` : string (required)
- `resolution` : object
  - {width, height} in pixels, each 1..16384
- `renderer` : string
  - 'standard', 'physical', 'redshift' or 'hardware'; or a RDATA_RENDERENGINE_* constant for a third-party engine
- `fps` : number
- `frame_range` : object
  - {start, end}

## create_take

- 分组：shot_setup
- 标题：Create Take

Create or update a Take wired to a camera and RenderData.

参数：

- `name` : string (required)
- `camera` : object
- `render_data` : object

## set_take_override

- 分组：shot_setup
- 标题：Set Take Override

Write per-Take parameter overrides onto a node; ids are checked against the target's description first. Overriding a Python-bearing node is separately gated; the refusal names the preference.

参数：

- `take` : object (required)
- `target` : object (required)
- `values` : object (required)
  - id -> overridden value. Dot-separated DescID from get_entity_description, e.g. '1100' or '903.1000' (sub-channel: 1000/1001/1002 = X/Y/Z). Vectors: {x,y,z} or [x,y,z]; a rotation: {heading,pitch,bank} in radians; links (tag target, channel shader): a handle d…

## set_transform

- 分组：transforms
- 标题：Set Transform

Write an object's local or global transform. Cinema 4D is left-handed: +X right, +Y up, +Z forward into the scene, so "forward" is +Z, not -Z. Rotation is {heading, pitch, bank} in radians; a positive heading turns from +Z toward -X. To aim something, prefer a Target Expression tag over computing this - but note the other direction too: while an object carries a Target Expression (or any tag driving its rotation), the tag wins on every scene evaluation and a rotation written here looks ignored. Remove the tag first if you mean to set the angles yourself.

参数：

- `handle` : object (required)
- `matrix` : object (required)
  - {position?, rotation?, scale?}; position and scale [x,y,z]; rotation {heading, pitch, bank} in radians (heading about Y, pitch about X, bank about Z)
- `space` : string (default="local", enum=["local", "global"])
  - local is relative to the parent (what the Coordinates manager shows); global is world

## get_transform

- 分组：transforms
- 标题：Get Transform

Read an object's position, rotation and scale, in the space set_transform writes - so a read can be edited and written straight back. `frames` samples the scene at each frame instead; the playhead is restored.

参数：

- `handle` : object (required)
- `frames` : array
- `space` : string (default="local", enum=["local", "global"])
  - local is relative to the parent (what the Coordinates manager shows); global is world

## get_selection

- 分组：selection
- 标题：Get Selection

Read the active selection - all three Cinema 4D keeps: selected objects, active tag, active material. `primary` is the first selected object, set even when several are (Cinema 4D's own active object is then null).

## set_selection

- 分组：selection
- 标题：Set Selection

Replace or extend the active selection. Takes object, tag and material handles — Cinema 4D selects all three, and each has its own selection, so replacing objects leaves the active material alone. An empty `handles` with mode=replace clears all three. Selecting is itself an undo step, as it is in Cinema 4D, so count it when working out how many steps to undo.

参数：

- `handles` : array (required)
  - objects, tags and materials, mixed freely; each kind is selected independently of the others
- `mode` : string (default="replace", enum=["replace", "add", "remove"])
  - 'replace' with an empty handles list clears every selection; otherwise it replaces only the kinds named

## move_in_hierarchy

- 分组：hierarchy
- 标题：Move in Hierarchy

Reparent, promote, or reorder a node in the hierarchy.

参数：

- `handle` : object (required)
- `new_parent` : object
- `index` : integer
- `mode` : string (default="reparent", enum=["reparent", "promote", "reorder"])
- `keep_world_transform` : boolean (default=true)
  - keep the object where it is in the world (default). false keeps its local transform instead, so it moves with the new parent

## clone_entity

- 分组：hierarchy
- 标题：Clone Entity

Deep-copy an entity and insert the copy beside the original, or under `new_parent`. Returns the copy's handle; the original is untouched.

参数：

- `handle` : object (required)
- `new_parent` : object
- `name` : string

## send_modeling_command

- 分组：modeling
- 标题：Send Modeling Command

Apply a Cinema 4D modeling operation to whole objects, or to the part of a mesh you selected with set_mesh_selection. Pass `selection` to scope it: `subdivide` with selection='polygon' subdivides only the selected polygons, and `split` (moves the selection out into a new object, leaving a hole) and `disconnect` (breaks the selection away from its neighbours) do nothing without one. `split` and `current_state_to_object` leave the source in the scene and return it under `sources`; use those handles afterwards, not the ones you passed in. `connect` merges one object's hierarchy, so pass the parent whose children you want joined, not a list of siblings. `melt` dissolves selected points or edges into the surrounding polygons; it needs a selection and on some topology changes nothing. `optimize` with no options welds coincident points, removes degenerate polygons and drops unused ones - the same defaults as the Optimize dialog; pass MDATA_OPTIMIZE_* options to change that. `explode_segments` *replaces* the object it is given: the handle you passed stops resolving and the node that took its place comes back under `sources`, with the pieces under `handles`. Holds Cinema 4D's UI for as lon…

参数：

- `command` : string (required, enum=["current_state_to_object", "connect", "subdivide", "optimize", "triangulate", "untriangulate", "explode_segments", "melt", "make_editable", "split", "disconnect"])
- `targets` : array (required)
- `options` : object
- `selection` : string (default="all", enum=["all", "point", "polygon", "edge"])
  - what to operate on: the whole object, or the point/polygon/edge selection set by set_mesh_selection. 'split' and 'disconnect' require a selection

## get_mesh

- 分组：modeling
- 标题：Get Mesh

Read points/polygons off an editable mesh, or segments off a spline; `include` applies to both.

参数：

- `handle` : object (required)
- `include` : string (default="both", enum=["points", "polygons", "both", "spline"])
  - 'spline' = segments; 'both' = points and, for a spline, segments

## set_mesh

- 分组：modeling
- 标题：Set Mesh

Overwrite points (and optionally polygons) of an editable object. Changing the point or polygon count re-allocates it and changes its id, so the handle you called with stops resolving — use the one in the response from then on.

参数：

- `handle` : object (required)
- `points` : array (required)
  - [x,y,z] each, relative to the object's own axis, as get_mesh reports
- `polygons` : array

## set_mesh_selection

- 分组：modeling
- 标题：Set Mesh Selection

Replace point/polygon/edge selection state on an editable mesh. This is what send_modeling_command's `selection` operates on - select here, then run that command with a matching `selection` to scope it. Also switches Cinema 4D's editor to the matching component mode and makes the object active. Edge indices are per distinct edge; Cinema 4D stores one bit per *polygon* edge, so raw GetEdgeS() shows a higher count for any edge two polygons share. The count returned is in the same space as the indices you passed.

参数：

- `handle` : object (required)
- `selection_type` : string (required, enum=["point", "polygon", "edge"])
- `indices` : array (required)
- `mode` : string (default="set", enum=["set", "add", "remove"])

## add_user_data

- 分组：user_data
- 标题：Add User Data

Add a User Data slot to any entity. `options` is what makes the slot usable — min/max/step, unit, customgui — and an unknown key there is refused, not dropped.

参数：

- `handle` : object (required)
- `name` : string (required)
- `type` : string (required, enum=["float", "integer", "string", "bool", "vector", "link"])
- `options` : object
  - min/max/step/unit on float/integer/vector only; default, and customgui, on any. unit: degree/float/int/long/meter/percent/real/time (or the SDK spelling, DESC_UNIT_PERCENT). customgui by type: float realfield/realslider/realslideronly; integer longfield/longs…

## list_user_data

- 分组：user_data
- 标题：List User Data

Enumerate User Data slots on a target.

参数：

- `handle` : object (required)

## remove_user_data

- 分组：user_data
- 标题：Remove User Data

Remove a User Data slot by its DescID.

参数：

- `handle` : object (required)
- `desc_id` : string (required)

## list_animation_tracks

- 分组：animation
- 标题：List Animation Tracks

List an entity's animated channels. Returns the track_id the other animation tools take; start here.

参数：

- `handle` : object (required)

## get_keyframes

- 分组：animation
- 标题：Get Keyframes

Read every key on one animation track - frame, value, interpolation.

参数：

- `handle` : object (required)
- `track_id` : string (required)
  - dot-separated DescID, e.g. '903.1000'; ids from list_animation_tracks

## remove_keyframe

- 分组：animation
- 标题：Remove Keyframe

Remove one key from one track. Errors if there is no key at that frame rather than reporting success.

参数：

- `handle` : object (required)
- `track_id` : string (required)
  - dot-separated DescID, e.g. '903.1000'; ids from list_animation_tracks
- `frame` : integer (required)

## remove_animation_track

- 分组：animation
- 标题：Remove Animation Track

Remove one animation track, or every track on the entity with `all_tracks: true`. One or the other is required - there is no default.

参数：

- `handle` : object (required)
- `track_id` : string
  - one track to remove; dot-separated DescID, e.g. '903.1000'; ids from list_animation_tracks
- `all_tracks` : boolean
  - remove every track on the entity; mutually exclusive with track_id

## list_graph_nodes

- 分组：node_graphs
- 标题：List Graph Nodes

List the nodes of a node-material or Xpresso graph, with the node_ids and port_ids the other graph tools take — read them here, because the spelling is per node space: the standard space uses short names ('color', 'roughness'), Redshift reverse-DNS ones, Xpresso numbers. Ports carry a human `label`. `include_values` adds the current value — otherwise unreadable without writing it — and a choice port's `options`.

参数：

- `material` : object (required)
  - material (node_material) or object with an Xpresso tag
- `graph_type` : string (required, enum=["node_material", "xpresso"])
- `node_space` : string
  - node_material only; default = active space
- `include_params` : boolean
  - also report each node's own settings (Xpresso): id, name, datatype, current value and, for a dropdown, its allowed values - the ids apply_xpresso_graph writes through a node's params
- `include_values` : boolean (default=false)
  - node_material: also report each input port's current value - the only way to read one without writing it. Off by default because one Redshift material node has over a hundred ports

## list_graph_node_assets

- 分组：node_graphs
- 标题：List Graph Node Assets

List the node ids the apply_*_graph tools accept for a node space. Call before building a graph.

参数：

- `node_space` : string (default="xpresso")
  - 'xpresso' for Xpresso operator ids; a node-material space id (get_graph_spaces reports them) for node-template asset ids
- `filter` : string
  - case-insensitive substring; node-template ids run to the 1000s

## get_graph_spaces

- 分组：node_graphs
- 标题：Get Graph Spaces

Report which graphs a material or object exposes and which is active. Call it first to learn the graph_type and node_space the other tools here want.

参数：

- `material` : object (required)
  - material (node_material) or object with an Xpresso tag

## apply_node_material_graph

- 分组：node_graphs
- 标题：Apply Node Material Graph

Build or mutate a material's node graph. Takes either the {nodes, connections} shape or maxon's own graph-description format; see the `description` parameter. Call list_graph_node_assets for valid asset ids; in a graph description a `$type` takes the id `#`-prefixed ('#~standardmaterial') and a port key the tail form ('#~base_color'), else the host reads them as translated UI labels. Nodes are added, never replaced: to wire a new node to one already in the graph, put that node's node_id (from list_graph_nodes) in the connection instead of re-declaring it - re-declaring creates a second copy.

参数：

- `material` : object (required)
  - the material to build the graph on
- `description` : object (required)
  - {nodes:[{key, asset_id, name?}], connections:[{from_node, to_node, from_port?, to_port?}]}, or maxon graph-description format - scopes nested under port names, type in $type
- `node_space` : string
  - node_material only; default = active space

## apply_xpresso_graph

- 分组：node_graphs
- 标题：Apply Xpresso Graph

Build or mutate the Xpresso graph on an object, creating the Xpresso tag if it has none. Adding a Python node is separately gated; the refusal names the preference.

参数：

- `target` : object (required)
  - object to carry the Xpresso tag; the tag is created if absent
- `description` : object (required)
  - {nodes:[{key, asset_id|node_id, name?, params?, ports?}], connections:[{from_node, to_node, from_port?, to_port?}]}. `key` is yours: connections reference it and the response maps it to the node_id. `params` writes the node's own settings as {param_id: value}…

## set_material_surface

- 分组：node_graphs
- 标题：Set Material Surface

Change how an existing material looks, in renderer-neutral terms — color, roughness, metalness, ior, reflectance, transmission, emission_color, emission_strength — without knowing the renderer's port ids. One call replaces list_graph_nodes plus a set_graph_port per property. Writes into the material's own node space, not whichever one the Material Manager is showing. Keys the space has no port for come back named rather than silently dropped: the standard space has no metalness (it switches bsdftype instead), no transmission scalar and no emission strength.

参数：

- `material` : object (required)
- `surface` : object (required)
  - material shading, in renderer-neutral terms, written onto the graph the renderer actually reads: color, roughness (0 smooth..1 rough), metalness, ior, reflectance, transmission, emission_color, emission_strength. Beats setting one legacy channel and leaving t…
- `node_space` : string
  - node_material only; default = active space

## set_graph_port

- 分组：node_graphs
- 标题：Set Graph Port

Set one input port's value on a node-material or Xpresso graph node. A choice port also takes any label from its list_graph_nodes `options` in place of the number. Xpresso operators can have several inputs sharing one port id (a Math node's two Inputs are both 2000) and Cinema 4D keeps a single value for them, so a write applies to all of them and the response says so. Feed two inputs differently by connecting a separate node to each.

参数：

- `material` : object (required)
  - material (node_material) or object with an Xpresso tag
- `graph_type` : string (required, enum=["node_material", "xpresso"])
- `node_id` : string (required)
  - from list_graph_nodes
- `port` : string (required)
  - input port id, from list_graph_nodes. Prefer the qualified 'main.sub' form: operators whose inputs share a main id (a Math node's two Inputs, both 2000) hold a separate value per port, and the bare id reaches only the first. Ports reported with accepts_value=…
- `value` : ['number', 'integer', 'string', 'boolean', 'object', 'array'] (required)
- `node_space` : string
  - node_material only; default = active space
- `frame` : integer
  - also keyframe the port here - set_keyframe cannot address a node port

## remove_graph_node

- 分组：node_graphs
- 标题：Remove Graph Node

Delete a node from a node-material or Xpresso graph.

参数：

- `material` : object (required)
  - material (node_material) or object with an Xpresso tag
- `graph_type` : string (required, enum=["node_material", "xpresso"])
- `node_id` : string (required)
  - from list_graph_nodes
- `node_space` : string
  - node_material only; default = active space

## list_mograph_clones

- 分组：mograph
- 标题：List MoGraph Clones

Read per-clone positions off a MoGraph generator (Cloner/Matrix/Tracer/...), relative to that generator.

参数：

- `handle` : object (required)
  - Cloner / Matrix / Tracer generator

## list_layers

- 分组：layers
- 标题：List Layers

Enumerate LayerObjects in the document.

## create_layer

- 分组：layers
- 标题：Create Layer

Create a layer at the layer root; returns its handle.

参数：

- `name` : string (required)
- `color` : array

## set_entity_layer

- 分组：layers
- 标题：Set Entity Layer

Assign an object, tag or material to a named layer.

参数：

- `target` : object (required)
- `layer` : object (required)

## get_entity_layer

- 分组：layers
- 标题：Get Entity Layer

Read the layer currently assigned to a target.

参数：

- `target` : object (required)

## set_layer_flags

- 分组：layers
- 标题：Set Layer Flags

Toggle a layer's visible/render/lock flags.

参数：

- `layer` : object (required)
- `flags` : object (required)
  - {visible?, render?, lock?}
