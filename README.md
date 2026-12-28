<div align="center">

# Cluau

**Roblox Studio тоглоом хийхэд зориулсан Claude skill**
**A Claude skill for building Roblox Studio games the right way**

Modern strict Luau · Exploit-proof networking · Session-locked DataStores · Fair monetization · Hand-crafted UI — not AI slop

[![CI](https://github.com/d3vnmd/cluau/actions/workflows/ci.yml/badge.svg)](https://github.com/d3vnmd/cluau/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/d3vnmd/cluau?sort=semver)](https://github.com/d3vnmd/cluau/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-informational.svg)](LICENSE)

[Монгол](#монгол) · [English](#english)

</div>

---

## Монгол

### Cluau гэж юу вэ?

**Cluau** нь Claude-ийг Roblox-ийн **ахлах инженер + тоглоомын дизайнер + UI зураач** болгодог skill юм. Энэ нь хоёр амлалт дээр суурилсан:

1. **Алдаатай, хуучирсан, аюултай код бичихгүй.** `wait()`, `spawn()`, `BodyVelocity`, `Humanoid:LoadAnimation`, `FindPartOnRay`, `SetPrimaryPartCFrame` гэх мэт deprecated API-г хэзээ ч ашиглахгүй. Бүх RemoteEvent сервер дээр төрөл, хязгаар, хурд, эзэмшил, төлөвөөр шалгагдана. Клиентэд мөнгө, damage, үнэ, шагналын талаар хэзээ ч итгэхгүй.
2. **"AI slop" UI хийхгүй.** Ягаан-цэнхэр градиент, emoji товч, бүх зүйл голдоо, `TextScaled` хаа сайгүй, "Welcome to the Game!" гэх мэт загварлаг бус зүйлгүй. Оронд нь тоглоомын өнгө төрхөөс гаргасан design token систем, жинхэнэ hover/pressed/disabled төлөв, утас/компьютер/геймпад бүгдэд ажиллах responsive байрлал.

### Юу багтсан бэ?

| Хэсэг | Агуулга |
|---|---|
| `SKILL.md` | Гол "prompt": ажиллах дараалал, заавал хийх өөрийгөө шалгах жагсаалт, архитектур, аюулгүй байдал, UI зарчим, өгөгдөл, монетизаци, гүйцэтгэл |
| `references/` | 30 гүнзгий гарын авлага (шинэ: **3D загварын хэмжээ, төсөв, Blender жор**, analytics/telemetry, UI дэлгэцийн 10 жор): modern Luau, deprecated API (албан ёсны docs-оос автоматаар үүсгэсэн 616 API), архитектур, **тоглоомын 14 төрлийн playbook**, Server Authority, аюулгүй байдал, DataStore, UI design system, гүйцэтгэлийн хатуу төсөв, монетизаци ба 2026 оны бодлого, **3D загвар/Blender/asset pipeline**, **polish, QA, launch**, sharp-edges (78 алдаа), toolchain, монгол нэр томьёо |
| `templates/` | 33 бэлэн Luau модуль (шинэ: **`Format`** — тоог зөв товчилно; **`PresenceGate`** — pre-roll зар дуусаагүй тоглогчийг тоглолтод оруулахгүй; `PlayerTextService`, `TelemetryService`) (`Restock`, `LiveOpsService`, `NpcService`, `AudioController` шинээр орсон): bootstrap, `Net`, `Guard`, `RateLimiter`, `Trove`, `Config`, `BufferCodec`, session-lock-той `DataService`, давхардалгүй `MonetizationService`, `ShopService`, `ModerationService`, **`TradeLogic`/`TradeService` (dupe-гүй солилцоо)**, **`RoundService`**, **`LeaderboardService`**, **`InputController` (Input Action System)**, `MovementService`, `Theme` (+ **7 дизайн preset**), `Components` (spring хөдөлгөөнтэй товч), `Spring`, `UIController` |
| `scripts/luau_lint.py` | 71 гар дүрэм (шинэ: `TouchEnabled`-ээр төхөөрөмж таах, хуучирсан `AudioPlayer.AssetId`, `PlayerAdded` дээр round эхлүүлэх, `DeserializeValue`-г pcall-гүй дуудах; хуучирсан `.magnitude`/`cf.p`/`:lerp`, R15 `Motor6D`, хурд хязгааргүй текст) (аюулгүй байдлын CL110–CL122 орсон) + **Roblox-ийн албан ёсны docs-оос үүсгэсэн 391 deprecated нэр**. Зөв Luau-г (`math.pow`, `unpack`) буруу гэж тэмдэглэдэггүй |
| `scripts/model_check.py` | **3D загвар шалгагч:** `.fbx`/`.gltf`/`.glb`/`.obj` файлыг уншиж triangle, UV, материал, n-gon, нүх, ясны жин, texture, хэмжээг (stud-ээр) Roblox-ийн хязгаар болон төрөл тус бүрийн төсөвтэй харьцуулна |
| `scripts/blender_export.py` | Blender дотор ажиллана: экспортоос өмнө шалгаад, Roblox-ийн албан ёсны тохиргоогоор экспортлоод, `model_check.py`-р дахин шалгана |
| `scripts/scaffold.py` | Rojo төсөл үүсгэгч (Selene, StyLua, Rokit, `.luaurc`) |
| `scripts/style_tile.py` | **Style tile:** өнгө, фонт, товчны бүх төлөв, HUD/дэлгүүрийн жишээг HTML-ээр зурж, код бичихээс өмнө харуулна |

### 1.8 хувилбарт юу шинэ вэ? — Алдаа бүрийг хайж олсон

UI, 3D загварын хэрэгсэл, сул байсан гарын авлагуудыг мөр бүрээр нь шалгаж, fuzz хийж (1,500 эвдэрсэн файл), Luau-г
strict горимоор type-check хийж, Blender 5.3.1 дээр жинхэнэ экспорт хийж туршсан.

- **Загвар шалгагч гацдаг, унадаг байсан:** тасарсан ASCII FBX дээр мөнхөд гацдаг, эвдэрсэн binary FBX санах ойг
  дүүргэж унадаг байсан. Одоо эвдэрсэн файл бүрт ойлгомжтой хариу өгнө. 10 шинэ тест — бүгд 1.7.0 дээр унадгийг
  шалгасан. glTF-ийн `my%20mesh.bin` гэх мэт нэрийг "олдсонгүй" гэдэг байсныг зассан.
- **UI-ийн алдаа:** 999,999 → "1000K" гэж харуулдаг байсан (одоо "1.0M"); утсан дээр дэлгүүрийн товч ~27 px болж
  жижигэрдэг байсан (одоо хэзээ ч 44 px-ээс жижиг болохгүй, доошоо гүйлгэнэ); самбарын хоосон хэсэгт дарахад
  цонх хаагддаг байсан; Escape товч Roblox-ийн цэсийнх; дэлгүүр нээлттэй үед тоглоомын товчнууд ажилладаг, гүйлт
  зогсохгүй байсан — бүгдийг зассан. Төхөөрөмжийг `PreferredInput`-ээр танина.
- **Өнгөний контраст:** rarity-ийн нэр уншигдахааргүй байсан (2.17:1). Одоо preset бүр уншигдах `RarityText`
  өнгө үүсгэнэ (≥ 4.6:1), шалгагч илүү олон хослолыг шалгана.
- **Бүх 33 Luau загварыг strict type-check хийсэн:** 23 анхааруулгаас 0 болсон; CI-д шинэ шалгалт нэмсэн.
- **Сул хэсгүүдийг бүрэн болгосон:** 2D тоглоом (шинэ docs), машины ownership, pathfinding-ийн хязгаар
  (3,000 stud), NPC-ийн мэдрэхүй, VFX-ийн pool модуль, post-processing, аудио, notification (13+, өдөрт 1),
  урилга/referral. Workflow бүр "Хэзээ дууссан бэ" шалгууртай боллоо.
- **VFX-ийн буруу зөвлөгөөг зассан:** унтраасан `Highlight` ч 255 слотын нэгийг эзэлдэг тул устгах хэрэгтэй.

### 1.7 хувилбарт юу шинэ вэ? — Roblox-ийн 12-р сарын мэдээг бүрэн шалгасан

Roblox-ийн албан ёсны docs-ийг 12-р сарын 12-оос 26 хүртэл (168 файл) мөр бүрээр нь харьцуулж, DevForum-ын зарлалуудыг шалгасан.

- **Pre-roll видео зар (12-р сарын 15-аас):** утсаар тоглож буй тоглогчид тоглоом ачаалагдах үед 5 секундийн дараа алгасах боломжтой зар үзэж магадгүй. `PlayerAdded` зар эхлэхээс өмнө ажилладаг тул round, таймер, tutorial зар үзэж байх хооронд эхэлчихдэг. Шинэ **`PresenceGate`** нь `Player.Presence == Connected` болтол хүлээнэ. **`RoundService`-ийн алдааг зассан:** зар үзэж буй тоглогчийг round-д татан оруулдаг байсан. Lint CL120/CL121 ийм кодыг барина. Studio-д Player Emulator → *Show Preroll Ad*-аар туршина.
- **Санамсаргүй бүтээгдэхүүний (loot box) шинэ FAQ:** Robux-оор дэлгүүрийг шинэчлэх (reroll) мөн loot box-д тооцогдоно; магадлал 100% болох ёстой (эсвэл тайлбар); pity систем; ашиггүй шагнал хориотой; зар үзсэний шагнал санамсаргүй байж болохгүй.
- **Зарын шагнал зөвхөн 13+ насныханд:** 4 асуултын шалгалт, тусдаа "Rewarded campaign 13+" кампанит ажил.
- **`SerializationService:SerializeValue`:** `CFrame`, `Vector3`, `Color3`-ийг `buffer` болгож DataStore-д хадгалах шинэ албан ёсны арга. Lint CL122 нь `DeserializeValue`-г `pcall`-гүй дуудахыг барина.
- **Алдаа зассан:** `BindToSimulation`-ий анхдагч давтамж 30 Hz биш, одоо 60 Hz болсон; skill буруу хэлж байсан.
- **Бусад:** солилцоонд бүртгэл баталгаажуулалт (`IsVerified(Enum.VerifiedLevel.Low)`), `CreatePlatformContentAsync` (asset нийтлэх шинэ арга, lint CL027), `Workspace.ReplicationFrequency/Throughput`, мэдэгдлийг цаг товлож илгээх, `Atmosphere.StartDistance`, аудио debug хэрэгсэл, SLIM-ийн шинэ дүрэм, Character Controller-ийн `UIState`, Team Test олон session, туршилтын segment, voxel buffer (зөвхөн Early Access).

### 1.6 хувилбарт юу шинэ вэ? — 3D загвар том студи шиг

- **Загвар шалгагч (`model_check.py`):** `.fbx` (binary ба ASCII), `.gltf`, `.glb`, `.obj` файлыг ямар ч програм суулгалгүй уншаад Roblox-д орох эсэхийг хэлнэ: 20,000 triangle-ийн хязгаар, нэг UV, нэг материал, 4-өөс олон ясны жин, нэгээс олон анимэйшн, хэт том texture, нүхтэй mesh, хэмжээ stud-ээр. Blender-ийн жинхэнэ экспорт болон assimp-ийн 50 гаруй туршилтын файл дээр шалгасан.
- **"Загвар 100 дахин том орж ирлээ" асуудлыг шийдсэн:** Blender-ийн анхны FBX тохиргоо загвар бүрт 100× scale тавьдгийг Blender 5.3 дээр хэмжиж баталгаажуулсан. Skill одоо яг ямар тохиргоо хэрэгтэйг хэлж, шалгагч нь үүнийг автоматаар барина.
- **Blender-ийн туслах скрипт (`blender_export.py`):** Blender дотроос экспортлохоос өмнө units, transform, triangle, UV, материал, ясны жин, cage, action-ийг шалгаж, алдаа байвал экспортлохгүй. Албан ёсны тохиргоогоор (FBX Unit Scale, Y Up, Embed Textures, Leaf Bones off) экспортлоно. Жинхэнэ Blender 5.3 дээр туршсан.
- **Төрөл бүрийн төсөв:** prop, kit, hero, character, accessory, layered, foliage × obby, simulator, tycoon, social, shooter, horror, RPG, racing. Жишээ нь simulator-ын prop ≈ 1,500 triangle, 512² texture.
- **Шинэ гарын авлага `model-specs.md`:** хатуу хязгаарууд (эх сурвалжтай), texture-ийн хэмжээ, scale/тэнхлэг, Blender/Maya жор, Studio-ийн import тохиргоо, collision/SLIM, "шинж тэмдэг → шалтгаан → засвар" хүснэгт.
- **Платформын шинэчлэл:** `ProceduralModel` (хэмжээ өөрчлөхөд дахин үүсдэг шат, хашаа), terrain-ийн 41 өөрийн материал (`Terrain:SetMaterialSlot`), 2027-02-18-ны Avatar Joint Upgrade-д бэлтгэх import тохиргоо.

### 1.5 хувилбарт юу шинэ вэ? — Roblox-ийн хамгийн сүүлийн өөрчлөлтүүд, том студийн хэмжилт

- **12-р сарын 12-ны албан ёсны docs-оор шинэчилсэн:** Roblox `.magnitude`, `.unit`, `cf.p`, `v.x`, `:lerp` зэрэг жижиг үсэгтэй нэрсийг deprecated болгосон. Linter нь тэднийг барьж, `migrate_legacy.py` автоматаар засна (`item.unit` гэх мэт таны өөрийн хүснэгтийг хөндөхгүй).
- **2027-02-18-нд бүх R15 avatar өөрчлөгдөнө:** `Motor6D` хайдаг, `Neck.C0` бичдэг ragdoll/aim код ажиллахаа болино. Skill үүнийг анхааруулж, шинэ аргыг (`AnimationConstraint`, `IKControl`) зааж өгнө.
- **Pet нэр, самбарын текст:** Roblox шинэ дүрэм гаргасан — тоглогч бүр 60 секундэд нэг л удаа текст илгээх ёстой, эс бөгөөс тоглоомын бүх текстийг хязгаарладаг. Шинэ `PlayerTextService` үүнийг бүрэн хийдэг (шүүлт, хадгалалт, нэвтрэхэд дахин шүүх, үл үзэгдэх тэмдэгт арилгах).
- **Том студи шиг хэмжилт:** `TelemetryService` — шинэ тоглогч хаана гарч явдаг (onboarding funnel), дэлгүүр хэр зарагддаг, мөнгө хаанаас орж хаашаа гардаг. Roblox-ийн хязгаарыг (100 event нэр, 120 + 20×CCU/мин) автоматаар сахина.
- **Олдсон, засагдсан алдаа:** round тасрахад тоглогчид хоосон орон зайд унадаг байсан; respawn бүрт санах ой алдагддаг байсан; долоо хоногийн leaderboard Пүрэв гаригт reset болдог байсан (одоо Даваа); docs-ын feed-ийн зам өөрчлөгдөхөд хэрэгсэл чимээгүй хуучирдаг байсан.

### 1.4 хувилбарт юу шинэ вэ? — UI-г AI биш дизайнер хийсэн мэт

- **Дизайнер шиг ажилладаг:** mood (нэг мөр) → style tile → preset сонгох → "өөрийн болгох" → wireframe → squint test → бүх төлөв. Claude шууд Frame бичихгүй, эхлээд харагдах байдлыг харуулна.
- **7 preset, тус бүр өөр "хэлбэрийн хэл":** `lantern` (адал явдал), `meadow` (тайван ферм/pet), `candy` (simulator/obby — зузаан хүрээ, хатуу сүүдэр), `orbit` (sci-fi/shooter), `grimoire` (fantasy RPG — илгэн цаас), `hush` (horror — хайрцаггүй, удаан), `arena` (өрсөлдөөн — хавтгай, том үсэг). Зөвхөн өнгө биш: товчны хэлбэр, сүүдэр, гялалзалт, фонт, хөдөлгөөний "зан чанар".
- **Амьд товч:** chunky товч дарахад сүүдэр рүүгээ "суудаг", raised товч зөөлөн сүүдэр дээр хөвдөг — spring физикээр. Идэвхгүй товч бүдгэрсэн өнгө биш, саарал "унтраалттай" харагдана.
- **Контрастыг автоматаар шалгадаг:** preset бүр WCAG контрастын 6 дүрэм, жинхэнэ Roblox фонт, ≤ 3 фонтын гэр бүлийг давж байж л орно.
- **10 дэлгэцийн жор:** HUD (төрөл бүрээр), дэлгүүр, inventory, өдөр тутмын шагнал, quest, тохиргоо, үр дүн, trade, loading.
- **Lint:** UI кодонд шууд `Color3` бичих, нэг файлд 4+ фонт хэрэглэх — "AI slop"-ийн хоёр гол шинжийг барина.
- **Засвар:** modal-ийн panel scrim-ийн доор орох, toast-ийн thread гацах, chunky theme-д дэлгүүрийн карт хальж гарах алдааг зассан.

### 1.3 хувилбарт юу шинэ вэ? — бусад шилдэг skill-ээс дутуу байсныг нөхсөн

- **Workflow + router:** "шинэ тоглоом", "алдаа засах", "хуучин код шинэчлэх", "exploit хайх", "гацалт засах", "эдийн засаг тааруулах", "retention", "UI", "launch" гэх мэт 10 алхамчилсан playbook.
- **Өөр ямар ч Roblox skill-д байхгүй 3 хэрэгсэл:** хуучин кодыг автоматаар шинэчлэгч (`migrate_legacy.py`), төслийн аюулгүй байдлын зураглал (`audit_project.py` — remote бүр шалгагдсан уу, хурд хязгаарласан уу), эдийн засгийн симулятор (`economy_sim.py` — "grind wall"-ийг тоглогчоос өмнө олно).
- **Шинэ мэргэжлийн гарын авлага:** Studio MCP, Open Cloud (CI-аас publish), NPC AI, физик/машин, VFX, Audio API ба анимэйшн, ёс зүйтэй retention.
- **Шинэ template:** глобал дэлгүүрийн rotation (`Restock`, тесттэй), `LiveOpsService`, `NpcService`, `AudioController`, тоглоомын дизайны баримт бичгийн загварууд.
- **Хосолсон eval:** skill-тэй ба skill-гүй ижил асуултаар харьцуулж skill-ийн үр нөлөөг хэмждэг.

### 1.2 хувилбарт юу шинэ вэ? — өөрийгөө шалгадаг болсон

- **Тест:** цэвэр логиктой template-үүдэд (`RateLimiter`, `Guard`, `BufferCodec`, `Trove`, `TradeLogic`) Lune дээр Studio-гүйгээр ажилладаг 57 тест бий. Хамгаалалтыг санаатай устгахад тест унадаг эсэхийг (mutation) шалгасан.
- **Бие даасан review-г өөр дээрээ туршсан:** reviewer agent энэ хувилбарын шинэ template-үүдээс 2 HIGH, 7 MEDIUM алдаа олсон (trade crash-ийн үеийн dupe, map stream болоогүй үед унах, `writer(0)` төгсгөлгүй давталт…) — бүгдийг зассан.
- **Бие даасан review:** код бичсэний дараа зохиогчийн бодлыг мэдэхгүй шинэ `cluau-reviewer` agent кодыг "эвдэрсэн" гэж үзээд шалгана. Алдааны каталог 65 болж өргөжсөн (trade dupe, respawn race, streaming nil, teleport data trust…).
- **Хамгийн эрсдэлтэй системүүдийн template:** Trade, Round, Leaderboard, Input Action System.
- **Аюулгүй байдлын lint:** `SetAsync` player key-д, `PurchaseId`-гүй `ProcessReceipt`, хадгалахаас өмнө `PurchaseGranted`, зайн шалгалтгүй `Touched`/`ProximityPrompt`, шалгалтгүй remote гэх мэтийг автоматаар барина.
- **Eval:** монгол, англи 30 хүсэлтээр skill зөв асаж байгаа, хуучирсан код бичихгүй байгаа, монголоор хариулж байгааг хэмждэг.

### 1.1 хувилбарт юу шинэ вэ?

- **Албан ёсны Roblox docs-оос шалгасан.** Skill-д дурдсан бүх `Class:Method` (380+) Roblox-ийн `creator-docs`-д байгаа эсэхийг `tools/verify_api_refs.py` шалгадаг — зохиомол (hallucinated) API байхгүй. CI долоо хоног бүр Roblox шинэ API deprecated болгосон эсэхийг шалгана.
- **Том студи шиг сэтгэдэг:** тоглоомын төрлийг эхлээд тодорхойлж, түүнд тохирох архитектур (tower defense, simulator, shooter, farming, steal г.м. 14 төрөл), ownership map, гүйцэтгэлийн хатуу төсөв (KB/s, draw call, NPC тоо) ашиглана.
- **2026 оны өөрчлөлтүүд:** Server Authority, PhysicsService → `workspace`, Teleport GUID, `…Async` нэрс, Input Action System, Roblox Plus, DataStore-ийн шинэ хязгаар, нас-д суурилсан бүртгэл.
- **3D загвар ба чанар:** Blender экспорт тохиргоо, 20k триангл, PBR, instancing, SLIM LOD, free model шалгах, game feel, QA, launch checklist.
- **Шударга байдал:** Claude юу шалгасан, юу шалгаагүйгээ үнэнээр хэлнэ; тоглож үзээгүй бол "тест хийсэн" гэж хэзээ ч хэлэхгүй.

### Суулгах

**1. Claude Code — plugin marketplace (санал болгож байна)**

```
/plugin marketplace add d3vnmd/cluau
/plugin install cluau@cluau
```

**2. Claude.ai / Claude Desktop**

[Releases](https://github.com/d3vnmd/cluau/releases/latest) хуудаснаас `cluau-skill.zip`-ийг татаад → **Settings → Capabilities → Skills → Upload skill**.

**3. Гараар (Claude Code)**

```bash
# Хувийн (бүх төсөлд)
unzip cluau-skill.zip -d ~/.claude/skills/
# эсвэл тухайн төсөлд
unzip cluau-skill.zip -d .claude/skills/
```

### Хэрэглэх жишээ

Skill автоматаар идэвхжинэ — "Roblox" гэж хэлэхгүй байсан ч болно:

- "Обби тоглоомын checkpoint систем хийж өг, датаг нь хадгалдаг байх"
- "Simulator тоглоомд дэлгүүрийн UI хийж өг, гар утсан дээр ч гоё харагдах"
- "Энэ скрипт яагаад ажиллахгүй байна? `attempt to index nil with 'Humanoid'`"
- "Game pass худалдаж авахад 2× coin өгдөг болгох"
- "Миний тоглоом гацаад байна, юунаас болж байгааг олоход туслаач"

Илүү олон жишээ: [`docs/EXAMPLES.md`](docs/EXAMPLES.md)

### Linter ашиглах

```bash
python3 skills/cluau/scripts/luau_lint.py path/to/your/src
python3 skills/cluau/scripts/luau_lint.py --list-rules
```

```
src/Old.luau:7:1: error CL001 Deprecated `wait()` — use `task.wait()`.
src/Old.luau:24:18: error CL030 `Humanoid:LoadAnimation` is deprecated — use the `Animator` inside the Humanoid.
src/Hud.luau:43:7: warn CL090 `TextScaled = true` causes inconsistent text sizes ...
```

---

## English

### What is Cluau?

**Cluau** turns Claude into a senior Roblox engineer, systems-minded game designer and UI artist. It is built on two promises:

1. **No broken, deprecated or insecure code.** Every API exists today and is not deprecated; logic runs on the correct side of the client/server boundary; every remote is validated for type, range, rate, ownership and state; nothing about currency, damage, prices or rewards is trusted from the client; code survives lag, StreamingEnabled, respawns, players leaving mid-call and server shutdown.
2. **No AI-slop UI.** No default purple-blue gradients, emoji buttons, glass-on-glass, `TextScaled` everywhere or "Welcome to the Game!". Instead Claude works like a UI designer: a mood line from the game → a **style tile** rendered before any Frame → one of **7 genre presets** (each a full shape language: button style, depth, gloss, type pairing, spring motion) made the game's own → a wireframe from 10 screen recipes → real interaction states, safe-area-aware responsive layouts, and full mouse/touch/gamepad parity. Contrast is checked automatically.

### What's inside

```
cluau/
├── .claude-plugin/            plugin.json + marketplace.json (Claude Code plugin)
├── skills/cluau/
│   ├── SKILL.md               the core prompt (operating loop, rules, self-review gate)
│   ├── references/            30 deep-dive guides, loaded on demand
│   │   ├── luau-modern.md         strict types, task library, idioms, pitfalls
│   │   ├── deprecated-apis.md     hand-written migration guide + "NOT deprecated" table
│   │   ├── deprecated-index.md    GENERATED from official docs: 616 deprecated members
│   │   ├── platform-features.md   GENERATED: Roblox's agent-facing "use this now" feed
│   │   ├── genre-playbooks.md     14 genres: ownership, data, exploits, budgets, monetization
│   │   ├── server-authority.md    AuthorityMode=Server, BindToSimulation, limits
│   │   ├── assets-pipeline.md     art direction, PBR, LOD, rigs, lighting, procedural models, free models
│   │   ├── model-specs.md         hard limits, kind × genre budgets, Blender recipe, scale fixes, import settings
│   │   ├── polish-qa-launch.md    game feel, audio, accessibility, device lab, launch checklist
│   │   ├── analytics-telemetry.md funnels, economy, limits, Error Report / Observability workflow
│   │   ├── sharp-edges.md         78 ID'd bugs that ship (review format)
│   │   ├── toolchain-workflow.md  evidence levels, Rojo, CI, Studio MCP verification
│   │   ├── architecture.md        containers, replication, services/controllers, streaming
│   │   ├── networking-security.md threat model, validation, rate limits, anti-cheat
│   │   ├── data-persistence.md    session locking, ProfileStore, budgets, failure modes
│   │   ├── ui-design-system.md    how designers work → presets → tokens → components → anti-slop audit
│   │   ├── ui-screen-recipes.md   10 screen layouts (HUD by genre, shop, inventory, rewards, trade…)
│   │   ├── performance.md         profiling workflow, scripts, physics, network, memory
│   │   ├── monetization-policy.md ProcessReceipt, passes, loot-box odds, dark patterns
│   │   ├── game-design.md         loops per genre, progression math, economy, FTUE
│   │   ├── debugging-testing.md   error → cause → fix table, test checklists
│   │   └── mongolian-glossary.md  consistent Mongolian terminology
│   ├── templates/             33 production Luau modules + design-doc templates (lint-clean; pure ones unit-tested)
│   │   ├── server/            Main.server, DataService, MonetizationService, ShopService, ModerationService,
│   │   │                      TradeLogic + TradeService, RoundService, LeaderboardService, MovementService,
│   │   │                      PlayerTextService, TelemetryService
│   │   ├── client/            Main.client, UIController, InputController
│   │   ├── shared/            Net, Guard, RateLimiter, Trove, Config, BufferCodec, Restock, Spring, TextRules, TelemetryLogic, Format
│   │   └── ui/                Theme (tokens from a preset), ThemePresets (generated), Components (stateful, sprung)
│   ├── scripts/
│   │   ├── luau_lint.py       71 hand rules (security CL110–CL122, join gating CL120–CL121, asset publish CL027, input CL028, audio CL029, UI tokens CL097–CL098, datatype aliases CL024–CL025, R15 joints CL026) + 391 generated deprecated names
│   │   ├── data/              deprecated_apis.json (generated)
│   │   ├── scaffold.py        Rojo project generator
│   │   ├── migrate_legacy.py  safe automatic modernization of legacy Luau
│   │   ├── audit_project.py   remote/placement/persistence map of a codebase
│   │   ├── economy_sim.py     progression simulator with grind-wall detection
│   │   ├── model_check.py     .fbx/.gltf/.glb/.obj checker vs Roblox limits and genre budgets (stdlib only)
│   │   ├── blender_export.py  runs in Blender: preflight + export with the documented settings
│   │   └── style_tile.py      renders theme presets as HTML style tiles (palette, type, buttons, HUD mock)
│   └── assets/
│       ├── project/           default.project.json, selene.toml, stylua.toml, rokit.toml, .luaurc
│       └── themes/            7 design presets (JSON source of truth)
├── skills/cluau/workflows/    11 step-by-step playbooks (new game, debug, migrate, audits, UI, launch, 3D assets)
├── agents/cluau-reviewer.md   independent adversarial reviewer (Claude Code plugin agent)
├── evals/cases.json           39 Mongolian/English behavioral evals
├── tests/
│   ├── luau/                  Lune specs for pure templates + compile check of every template (128 tests)
│   ├── fixtures/              good/bad/security fixtures for the linter; Blender-exported models
│   └── test_*.py              linter, eval-grader tests
├── tools/
│   ├── build.py               validate + package release zips
│   ├── build_themes.py        validate presets (contrast, fonts) → generate ThemePresets.luau
│   ├── sync_deprecations.py   regenerate deprecation data from Roblox/creator-docs
│   ├── typecheck.py           luau-lsp strict type check of every template (generated sourcemap)
│   └── verify_api_refs.py     every Class:Member in the skill must exist in the docs
└── .github/workflows/         CI (tests, skill check, Luau syntax, docs verify), weekly docs drift, releases
```

### Install

**Claude Code — plugin marketplace (recommended)**

```
/plugin marketplace add d3vnmd/cluau
/plugin install cluau@cluau
```

**Claude.ai / Claude Desktop** — download `cluau-skill.zip` from the [latest release](https://github.com/d3vnmd/cluau/releases/latest), then **Settings → Capabilities → Skills → Upload skill**.

**Manual (Claude Code)** — unzip into `~/.claude/skills/` (personal) or `<project>/.claude/skills/` (shared with your team via git).

### Use

The skill triggers on any Roblox work — Studio, Luau, remotes, DataStores, UI, obby/simulator/tycoon/round-based games, Output errors, lag, exploits, game passes, Rojo — in English or Mongolian. Try:

- "Build a round-based lobby → intermission → match → results system with a synced countdown."
- "Make the shop UI for my cozy farming game. It must work on phones and with a controller."
- "Review this script for exploits and deprecated APIs." *(paste code)*
- "Add a 2× coins game pass and a 500-coin developer product."
- "Plan the architecture for a tower defense game that handles 1,000 enemies without lag."
- "What Blender export settings and triangle budget should my weapon models use?"
- "Give me a launch checklist for my obby."

### Tools

```bash
# Lint any Roblox codebase (no install needed)
python3 skills/cluau/scripts/luau_lint.py src/ --format json

# Generate a Rojo project with every template wired up
python3 skills/cluau/scripts/scaffold.py ./my-game --name my-game
cd my-game && rokit install && rojo serve

# Preview the UI presets (or your own theme JSON) before building screens
python3 skills/cluau/scripts/style_tile.py candy orbit -o tiles.html

# Check exported 3D models against Roblox limits and a genre budget
python3 skills/cluau/scripts/model_check.py Sword.glb --kind hero --genre shooter

# Inside Blender: preflight + export with the documented settings
blender -b Crate.blend --python skills/cluau/scripts/blender_export.py -- --out Crate.fbx
```

Suppress a finding with `-- cluau-ignore CL060` on the line, or `--!cluau-ignore-file` in the first lines of a file.

### Develop & release

```bash
python3 -m unittest discover -s tests   # linter tests (bad fixture + clean templates)
python3 tools/build.py check            # frontmatter, links, manifests, lint-clean templates
python3 tools/build.py package          # dist/cluau-skill-v<version>.zip + SHA256SUMS.txt
```

To publish a release: bump `version` in `.claude-plugin/plugin.json` and `marketplace.json`, add a `## [x.y.z]` section to `CHANGELOG.md`, then push a tag:

```bash
git tag v1.0.0 && git push origin v1.0.0
```

The **Release** workflow tests, packages and publishes the GitHub Release with install notes. See [CONTRIBUTING.md](CONTRIBUTING.md).

### How Cluau checks its own work

| Layer | What it proves | Command |
|---|---|---|
| Lune unit tests | Pure template logic (trades, buffers, limits, validation) behaves under edge cases | `lune run tests/luau/run.luau` |
| cluau-lint | No deprecated/unsafe patterns, security smells, UI slop | `python3 skills/cluau/scripts/luau_lint.py <src>` |
| Model check | Exported models fit Roblox limits and the genre budget (tested on real Blender exports) | `python3 skills/cluau/scripts/model_check.py <files>` |
| API verifier | Every API the skill mentions exists in Roblox's official docs | `python3 tools/verify_api_refs.py <creator-docs>` |
| Independent review | A fresh agent with no author context hunts shippable defects | `cluau-reviewer` agent / `references/review-workflow.md` |
| Evals | The skill triggers, answers in Mongolian, and emits lint-clean code | `python3 tools/run_evals.py run --cmd "claude -p"` |
| Paired evals | The skill beats the same model without it | `run_evals.py compare <baseline> <skill>` |
| Studio playtest | Real engine behavior — **still required**; nothing above replaces it | Server & Clients + a low-end phone |

### Staying current with Roblox

Roblox deprecates whole services on a cadence of months. Cluau tracks the official docs source:

```bash
git clone --depth 1 https://github.com/Roblox/creator-docs ../creator-docs
python3 tools/sync_deprecations.py ../creator-docs   # regenerate deprecation data + feature feed
python3 tools/verify_api_refs.py ../creator-docs     # every API the skill mentions must exist
```

The weekly **Roblox docs drift** workflow fails when the docs change, so a new release can follow.
Generated reference content derives from Roblox's creator-docs, licensed CC BY 4.0.

### Honest limits

Without a Studio connection, Claude cannot run your game. Cluau's code is checked against its rules, the linter, the official-docs verifier and a Luau syntax compile in CI. With Roblox Studio's MCP server connected, Cluau can play-test and read Output itself; otherwise always play-test (**Server & Clients** with 2+ players, plus a real low-end phone) before publishing.

### License

[MIT](LICENSE) © 2026 d3vnmd. Roblox, Roblox Studio and Luau are trademarks of Roblox Corporation; this project is not affiliated with or endorsed by Roblox.
