---
name: geoskill-frost-risk-mapping
description: Australian broadacre frost risk mapping development specification and legacy implementation reference.
---

# Australian Frost Risk Mapper — development specification (2026-12-05)

**Status:** Revised research-informed design; only an experimental multiscale relative-elevation baseline has been implemented, not validated. This section supersedes legacy methodology as the development target; legacy instructions below describe current code only. Preserve MIT attribution and existing implementation as baseline. No real farm data in this public repository.

## Objective and scope
Map persistent terrain susceptibility and historical meteorological frost exposure at sub-paddock scale for Australian broadacre farming, initially WA. Keep standalone, interoperable with Management Zone Builder. Crop injury and yield attribution are later optional modules, not inferred from temperature or NDVI alone.

## Inputs
- Required for terrain mode: georeferenced bare-earth DEM with vertical units metres, farm/paddock polygons, buffered surrounding terrain. Prefer 5–10 m or better where available; document accuracy, native resolution and provenance.
- Historical exposure: dated daily minimum air temperature from SILO, BOM, DPIRD or user station CSV; station coordinates, elevations, sensor height, screen/exposure, time zone and observation-day convention. Optional wind, humidity, cloud/radiation and satellite land-surface temperature (distinct from air temperature).
- Calibration: multiple quality-controlled simultaneous logger series across ridges, slopes, hollows and drainage outlets, plus reference station; optional crop-height measurements separately identified. Reserve independent locations and nights for validation.
- Optional later: cleaned yield, vegetation indices, crop/variety, sowing and phenology, field damage observations. Never require these for terrain mapping.

## Research-informed architecture and data availability (revision 2)

### Spatial scale
Use native terrain data for feature extraction; compare 36 m and 72 m predictions on withheld observations. Default management outputs to 72 m (0.5184 ha), with optional 36 m (0.1296 ha) detail. Aggregate temperature/event statistics with explicit semantics: event frequency, mean and cold-tail exposure are different quantities; do not average categorical labels or hide local cold spots. Preserve common grid origin, masks and area-weighted paddock intersections. A finer output grid is not evidence of finer observational accuracy.

### Published methods and implementation decisions
- **Lundquist et al. (2008)**: primary candidate for terrain-only cold-air pooling classification. Investigate slope, relative elevation percentile, curvature and along-valley changes in topographic amplification/valley geometry. Reproduce published definitions, thresholds and processing order before coding; verify original paper and supplementary material. Distinguish drainage-favoured valleys from pooling-favoured depressions; hydrological routing is a proxy, not a physical airflow simulation. Mountain-derived thresholds may not transfer to gently undulating WA terrain. Preserve terrain_susceptibility.py as an explicitly experimental comparator; its 100/300/700 m radii, weights and stabiliser are not research-derived parameters.
- **Sheridan et al. (2018)**: candidate dynamic air-temperature downscaling method, including variable atmospheric lapse rates, valley shelter/cooling and exposed terrain effects. Review exact equations and meteorological input requirements before implementation. Its numerical weather prediction inputs are not interchangeable with satellite skin temperature.
- **TIER (2020)**: candidate inversion-aware statistical interpolation of station temperatures; review source, licence, fitting requirements and transferable components before reuse. Compare against regularised regression and MARS/Gobbett. Do not assume a fitted inversion boundary or parameters apply to WA without evidence.
- **Gobbett et al. (2021)**: Australian farm-scale benchmark using logger-calibrated MARS with elevation and elevation variability. Reproduce where feasible; reported accuracy is study-specific, not an acceptance guarantee.
- **CSIRO/GRDC satellite research**: elevation, wind speed and time since sunset inform dynamic downscaling. Exact equations/coefficients and source code have not been obtained. Obtaining CSIRO equations, coefficients or code is explicitly out of scope by owner decision; do not pursue them as a project dependency. Do not describe the independent implementation as the CSIRO model.

### Data sources and acquisition pilot
- Himawari TERN HIM_SUR_LST: approximately 2 km, 10-minute land surface temperature; catalogue reported July 2015–June 2025, CC BY 4.0. Test NetCDF subset/DAP access for a small Kojonup area and selected nights; verify actual timestamps, units, quality flags, cloud masks, nighttime coverage, metadata, licence and retrieval limits before bulk download. Catalogue: https://doi.org/10.25901/1hww-x877 . Subset service: https://dap.tern.org.au/thredds/ncss/grid/landscapes/remote_sensing/himawari/v2024_0/HIM_SUR_LST/HIM_SUR_LST_2km_10min.ncml/dataset.html
- ECOSTRESS ECO_L2T_LSTE v3: nominal 70 m surface temperature, irregular acquisitions since 2018; free NASA Earthdata access subject to access requirements. Inventory cloud-free nighttime scenes around Kojonup before assuming usable sample size. Match exact acquisition times, quality flags and spatial footprints to predictions; use independent scenes for validation or separate training and test scenes. https://doi.org/10.5067/ECOSTRESS/ECO_L2T_LSTE.003
- DEM: national Geoscience Australia SRTM-derived ~30 m DEM as free baseline; investigate finer bare-earth DEM coverage via ELVIS (https://elevation.fsdf.org.au/). Farm-specific finer coverage remains unverified. Prefer actual terrain elevations for temperature predictors; hydrologically conditioned DEM may be a separate routing input.
- Atmospheric observations: DPIRD/BOM/on-farm wind and air temperature, humidity/cloud information if available; ERA5/ERA5-Land as candidate supplementary meteorological forcing, not ground truth. Calculate local solar sunset and elapsed time; retain UTC and AWST with explicit local night/date convention.
- Land surface temperature is not screen or crop-height air temperature. Maintain distinct variables and units, explicitly model/calibrate conversion if needed. Thermal infrared cloud gaps are unknown exposure, not absence of frost. Quantify clear-sky selection bias and observed-night coverage; duration from 10-minute samples is an estimate with gaps and sampling uncertainty.
- Data pipeline must support user-supplied local files and opt-in downloads, caching, provenance, checksum/quality checks, reproducible manifests and no publication of private farm boundaries or data. Start with a small pilot of frost and non-frost nights, not the whole archive.

### Revised development sequence and gates
1. Verify alternative primary-paper equations, thresholds and licences (excluding CSIRO implementation acquisition); record exact citations and implementation decisions. Test data acquisition for selected nights and DEM coverage.
2. Fix P0 safety/georeferencing issues and add regression tests. Implement Lundquist-inspired terrain classification in a separate module with synthetic open/closed valleys, slopes, flat terrain, missing data and edge/buffer tests; compare with existing baseline. Only call it a reproduction after checking against published examples.
3. Implement weather-dependent temperature downscaling using justified equations and calibration, benchmark against regional input and terrain-only approaches. Separate surface and air temperature products; evaluate 36 and 72 m grids independently.
4. Validate on withheld nights, locations and ECOSTRESS acquisitions; quantify errors, threshold detection, uncertainty and coverage. Without local air-temperature validation, absolute frost exposure remains experimental or withheld.
5. Historical frost analysis and management exports; crop injury/yield analysis later. No agronomic claims from unvalidated maps.

## Scientific methodology
1. Harmonise CRS, affine grid, units, bounds and masks; explicitly reproject/resample where needed, never assume equal array shape means alignment. Default configurable projected metric grid (WA pilot GDA2020/MGA zone 50 EPSG:7850); default to a 36 m modelling grid and a 72 m management grid, both configurable and snapped to a common origin with the existing 12 m farm grid; use native DEM resolution for terrain derivation and state effective model resolution. Derive terrain before clipping to fields, use a buffer at least as large as largest neighbourhood and test sensitivity to boundary.
2. Compute elevation, relative elevation/TPI and elevation standard deviation at candidate physical radii (e.g. 100, 300, 700, 1000 m), slope, curvature, depression depth, outlet/connectivity, terrain shelter and potential cold-air pathways. Radii are candidate design choices, not validated coefficients. Hydrological flow is only a proxy for cold-air drainage; compare open valleys versus enclosed hollows. Aspect/solar exposure optional and hemisphere-aware; retain only if supported.
3. Uncalibrated terrain-only mode: transparent relative susceptibility index or ranks, with documented weights, sensitivity and low-confidence label; no claims of absolute temperature or event probability. Regional daily weather may be reported separately as regional exposure. Any downscaled estimates without local calibration must be explicitly experimental and require documented transferable coefficients and source elevation; otherwise withhold pixel-level absolute exposure.
4. Calibrated mode: predict nightly local air temperature or deviation from reference station using terrain features and nightly weather covariates. Compare simple regularised regression baseline with MARS (multivariate adaptive regression splines) and other justified models. Permit inversions and weather-dependent terrain effects; do not impose fixed 6.5 C/km lapse rate or universal pooling/aspect coefficients. Account for background grid elevation and avoid double correction. Gobbett et al. demonstrated farm-scale 30 m mapping using logger calibration, elevation and elevation variability; reproduce methodology only when sufficient detail/data available, not assumed transferable accuracy.
5. Validate on withheld spatial groups and whole frost nights/seasons; avoid random pixel leakage. Report bias, MAE, RMSE, threshold precision/recall/F1, false negatives, calibration and spatial residuals, stratified by frost severity. Compare against uncorrected regional/station baseline. Quantify uncertainty from observations, terrain, model and historical extrapolation; flag out-of-domain cells/nights. Do not advertise operational accuracy until independent WA validation. Use uncertainty intervals only if calibrated.
6. Historical analysis: configurable default 30 complete years where available; retain actual dates and missingness, leap years and local observation-day definitions. Calculate annual and monthly/seasonal counts and probability of at least one threshold event, conditional on valid years; configurable 2, 0, -2 C thresholds as meteorological indicators, not universal injury thresholds. Calculate last spring frost per year and distributions; distinguish no events from no data. Historical frequency is not future forecast. Crop-stage windows and APSIM-based injury models deferred pending validation.

## Outputs
GeoTIFF/COG layers: terrain susceptibility 0–100 (relative, not probability), terrain covariates, confidence/data coverage, optional calibrated daily Tmin and uncertainty, mean annual threshold nights, seasonal event probability, spring last-frost quantiles; paddock GeoPackage/CSV summaries with area-weighted class fractions, counts and missing coverage. User-configurable classes, not legacy arbitrary frequency bands. Manifest: sources, licensing, units, CRS, transform, dates, model version, parameters, validation metrics, uncertainty and effective resolution. Provide local CLI first, optional desktop UI later. No silent uploads.

## Priorities and acceptance tests
P0: prohibit implicit synthetic inputs in real runs; synthetic mode explicit and labelled; honour correction=none; missing DEM is error for terrain mode; no-data stays masked (never zero risk); validate temperature units, dates, CRS, transforms, dimensions, DEM masks, and output georeferencing. Test mismatched grids, southern/northern aspect, missing dates, all-missing pixels, flat/sloping terrain, open/closed valleys, projected and geographic sources.
P1: terrain feature engine, buffered processing, aligned grid and terrain-only outputs; weather ingestion with provenance, local date alignment, configurable thresholds, seasonal/yearly summaries. Use tiled/chunked processing for multi-decade histories; tests for leap years, missing data, year boundaries and reproducibility.
P2: calibrated model training and independent evaluation, logger import, uncertainty and historical reconstruction. Pilot on WA farm with observed frost events; document performance and limitations.
P3: optional crop phenology, NDVI/yield comparison and damage modelling; distinguish association from causation, validate against independent field observations; separate susceptibility, exposure and damage products.
Keep baseline scripts untouched during specification phase; add regression tests before changes. Document decisions and evidence; do not claim tests run unless actually executed.

## References
- Lundquist et al. (2008), cold-air pooling terrain classification: https://doi.org/10.1029/2008JD009879
- Sheridan et al. (2018), temperature downscaling: https://doi.org/10.1175/JAMC-D-17-0140.1
- TIER candidate code reference (verify licence and paper before reuse): https://github.com/NCAR/TIER
- CSIRO satellite frost modelling presentation: https://www.csiro.au/CorporateAffairs/Vimeo/Randall-Donohue/video-transcript
- Himawari and ECOSTRESS dataset identifiers are listed above; verify catalogue details during acquisition pilot.
- Gobbett et al. (2021), Minimum temperature mapping augments Australian grain farmers’ knowledge of frost, Agricultural and Forest Meteorology 304–305, 108422. https://www.sciencedirect.com/science/article/pii/S0168192321001052
- CSIRO, Frost modelling (updated 2025): https://www.csiro.au/en/work-with-us/industries/agriculture/securing-our-agrifood-systems/climate-mitigation-and-adaptation-in-agriculture/frost-modelling
- FAHMA project context (2026 Perth GRDC update reporting; research direction, not a validated implementation specification): https://www.graincentral.com/news/grdc-update-satellites-reveal-crunch-times-for-frost/
- SILO climate data and CC BY 4.0: https://www.longpaddock.qld.gov.au/silo/
- BOM daily gridded temperatures (~5 km): https://www.bom.gov.au/climate/how/newproducts/IDCdtempgrids.shtml
- DPIRD frost tools: https://library.dpird.wa.gov.au/fc_factsheets/13/

## Legacy implementation documentation (reference only)

# 霜冻风险制图 | Frost Risk Mapping

Performs terrain correction and frost risk analysis on daily minimum temperature time-series rasters, for agricultural frost disaster warning, cropping system zoning, and ecological cold damage assessment. Core algorithm:

- **Terrain correction** (`apply_terrain_correction`): corrects the minimum temperature from a reference surface to the actual per-pixel terrain —
  · **Lapse rate** (default 6.5 °C/km): T(z) = T_ref − Γ·(z − z_ref), higher elevation means colder;
  · **Cold-air pooling**: uses the Topographic Position Index TPI (pixel elevation − neighborhood mean) to identify depressions, where pooling of descending cold air causes additional cooling (capped at −6 °C), forming "frost hollows";
  · **Aspect effect**: slope/aspect are derived from the DEM; in the northern hemisphere, south-facing slopes warm and north-facing slopes cool, with the effect strengthening as slope increases.
- **Frost statistics**: per-pixel statistics of frost frequency (fraction of days with Tmin ≤ threshold), number of frost days, first frost date, last frost date, and frost-free period (longest consecutive run of days with Tmin > threshold).
- **Risk classification**: frost frequency is classified into five levels — 0 none / 1 low / 2 moderate / 3 high / 4 severe.

`--synthetic` mode generates a DEM containing a ridge and a central depression (frost hollow), plus an elevation-influenced daily minimum temperature time series (flat reference surface + terrain correction), so the physical relationships — "temperature decreases with elevation", "high frost risk at high elevations / in depressions" — can be validated offline without network access or real data.

## Dependencies / 依赖

```bash
pip install 'numpy' 'rasterio' 'scipy'
```

## Usage / 使用方法

### Basic usage (bbox only; auto-synthesized)

```bash
python geoskill-frost-risk-mapping.py --bbox 116.0 39.0 117.0 40.0 --output-dir ./out
```

### Example 1: offline evaluation with synthetic data

```bash
python geoskill-frost-risk-mapping.py --bbox 116.0 39.0 117.0 40.0 --synthetic --n-dates 40 --output-dir ./out
```

### Example 2: custom frost threshold (e.g. −2 °C light frost)

```bash
python geoskill-frost-risk-mapping.py --bbox 116.0 39.0 117.0 40.0 --synthetic --threshold -2 --output-dir ./light_frost
```

### Example 3: real minimum-temperature time series + DEM

```bash
python geoskill-frost-risk-mapping.py --input tmin_ts.tif --dem dem.tif --threshold 0 --output-dir ./real
```

### Example 4: no terrain correction (use raw temperatures directly)

```bash
python geoskill-frost-risk-mapping.py --input tmin_ts.tif --correction none --output-dir ./raw
```

### Example 5: a different area

```bash
python geoskill-frost-risk-mapping.py --bbox 121.0 31.0 122.0 32.0 --synthetic --output-dir ./shanghai --quiet
```

## Output / 输出

| File | Format | Description |
|---|---|---|
| `frost_risk.tif` | GeoTIFF (float32) | Frost risk level 0-4, EPSG:4326 |
| `frost_free_period.tif` | GeoTIFF (float32) | Frost-free period (longest consecutive frost-free run, days) |
| `frost_frequency.tif` | GeoTIFF (float32) | Frost frequency (0-1) |
| `frost_stats.json` | JSON | Threshold/DEM range/mean frost statistics/risk distribution |
| `output-manifest.json` | JSON | Run manifest (inputs/outputs/QA/software versions) |

## Data Source / 数据源 / Source

- **Input**: local multi-band daily minimum temperature time-series GeoTIFF (one day per band) + optional DEM GeoTIFF (meters); when the DEM is omitted, synthetic terrain is used
- **Synthetic mode**: locally generated ridge+depression DEM and elevation-influenced minimum temperature field; no external data source
- **Methods**: lapse rate, TPI-based cold-air pooling, and aspect-driven radiation are all classic microclimatological methods

## Privacy / 隐私声明 / Privacy

- Fully offline by default; no network requests are made
- `--synthetic` mode reads no external data
- All computation is performed locally; user data is never uploaded

## License / License

MIT

---

<!-- ===== 中文原文 (Chinese Original) ===== -->

---
name: geoskill-frost-risk-mapping
description: '霜冻风险制图：由日最低温时序与 DEM 做高程递减率、冷空气湖（TPI 洼地）与坡向地形修正，逐像元统计霜冻频率/霜冻日数、初霜日、终霜日与无霜期，并分级霜冻风险。Frost risk mapping: terrain-corrected min-temperature (lapse rate, cold-air pooling via TPI, aspect) with frost frequency, first/last frost date, frost-free period and risk classification. 输出霜冻风险/无霜期/频率 GeoTIFF + 统计 JSON。'
---

# 霜冻风险制图 | Frost Risk Mapping

对日最低温时序栅格执行地形修正与霜冻风险分析，用于农业霜冻灾害预警、种植
制度区划与生态冷害评估。核心算法：

- **地形修正**（`apply_terrain_correction`）：把参考面上的最低温修正到逐像元
  实际地形——
  · **高程递减率**（lapse rate，默认 6.5°C/km）：T(z) = T_ref − Γ·(z − z_ref)，
    高程越高越冷；
  · **冷空气湖**（cold-air pooling）：用地形位置指数 TPI（像元高程 − 邻域均值）
    识别洼地，洼地积聚下泄冷空气而额外降温（封顶 −6°C），形成"霜穴"；
  · **坡向效应**（aspect）：由 DEM 解算坡度/坡向，北半球南坡增温、北坡降温，
    随坡度增大而增强。
- **霜冻统计**：逐像元统计霜冻频率（Tmin ≤ 阈值天数占比）、霜冻日数、初霜日、
  终霜日与无霜期（最长连续 Tmin > 阈值天数）。
- **风险分级**：由霜冻频率分为 0 无 / 1 低 / 2 中 / 3 高 / 4 严重 五级。

支持 `--synthetic` 模式生成含山脊与中央洼地（霜穴）的 DEM，以及受高程影响的
日最低温时序（平坦参考面 + 地形修正），无需网络和真实数据即可离线验证
"温度随高程递减""高海拔/洼地霜冻风险高"等物理关系。

## 依赖

```bash
pip install 'numpy' 'rasterio' 'scipy'
```

## 使用方法

### 基本用法（仅给 bbox，自动合成）

```bash
python geoskill-frost-risk-mapping.py --bbox 116.0 39.0 117.0 40.0 --output-dir ./out
```

### 示例 1：合成数据离线评估

```bash
python geoskill-frost-risk-mapping.py --bbox 116.0 39.0 117.0 40.0 --synthetic --n-dates 40 --output-dir ./out
```

### 示例 2：自定义霜冻阈值（如 -2°C 轻霜）

```bash
python geoskill-frost-risk-mapping.py --bbox 116.0 39.0 117.0 40.0 --synthetic --threshold -2 --output-dir ./light_frost
```

### 示例 3：真实最低温时序 + DEM

```bash
python geoskill-frost-risk-mapping.py --input tmin_ts.tif --dem dem.tif --threshold 0 --output-dir ./real
```

### 示例 4：不做地形修正（直接用原始温度）

```bash
python geoskill-frost-risk-mapping.py --input tmin_ts.tif --correction none --output-dir ./raw
```

### 示例 5：不同区域

```bash
python geoskill-frost-risk-mapping.py --bbox 121.0 31.0 122.0 32.0 --synthetic --output-dir ./shanghai --quiet
```

## 输出

| 文件 | 格式 | 说明 |
|---|---|---|
| `frost_risk.tif` | GeoTIFF (float32) | 霜冻风险等级 0-4，EPSG:4326 |
| `frost_free_period.tif` | GeoTIFF (float32) | 无霜期（最长连续无霜天数） |
| `frost_frequency.tif` | GeoTIFF (float32) | 霜冻频率（0-1） |
| `frost_stats.json` | JSON | 阈值/DEM 范围/平均霜冻统计/风险分布 |
| `output-manifest.json` | JSON | 运行清单（输入/输出/QA/软件版本） |

## 数据源 / Source

- **输入**：本地多波段日最低温时序 GeoTIFF（每波段一日）+ 可选 DEM GeoTIFF（米）；
  缺省 DEM 时用合成地形
- **合成模式**：本地生成山脊+洼地 DEM 与受高程影响的最低温场，无外部数据源
- **方法**：气温直减率、TPI 冷池与坡向辐射均为经典微气候学方法

## 隐私声明 / Privacy

- 默认完全离线运行，不发起任何网络请求
- `--synthetic` 模式不读取任何外部数据
- 所有计算在本地完成，不上传用户数据

## License

MIT
