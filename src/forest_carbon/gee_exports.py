"""Google Earth Engine export helpers."""

from __future__ import annotations

from .config import AppConfig


def _initialize_earth_engine():
    import ee

    try:
        ee.Initialize()
    except Exception as exc:
        raise RuntimeError(
            "Earth Engine initialization failed. "
            "Run 'earthengine authenticate' manually before executing GEE exports, "
            "or set credentials via the GOOGLE_APPLICATION_CREDENTIALS environment variable. "
            f"Original error: {exc}"
        ) from exc
    return ee


def _bhutan_aoi(ee_module, config: AppConfig):
    return ee_module.FeatureCollection(config.gee.aoi_feature_collection).filter(
        ee_module.Filter.eq(config.gee.aoi_filter_property, config.gee.aoi_filter_value)
    )


def start_agb_evi_exports(config: AppConfig) -> list[dict[str, str]]:
    if not config.gee.agb_2014_asset or not config.gee.agb_2020_asset:
        raise ValueError("Both gee.agb_2014_asset and gee.agb_2020_asset must be configured.")

    ee = _initialize_earth_engine()
    aoi = _bhutan_aoi(ee, config)
    modis_projection = ee.ImageCollection(config.gee.modis_evi_collection).first().projection()
    modis_scale = config.gee.modis_scale

    def _resample_to_modis(image):
        return image.resample("bilinear").reproject(crs=modis_projection, scale=modis_scale)

    agb_2014 = _resample_to_modis(ee.Image(config.gee.agb_2014_asset).select("agb").clip(aoi))
    agb_2020 = _resample_to_modis(ee.Image(config.gee.agb_2020_asset).select("agb").clip(aoi))

    evi_collection = (
        ee.ImageCollection(config.gee.modis_evi_collection)
        .filterDate(
            f"{config.science.base_year}-01-01",
            f"{config.science.projection_base_year}-12-31",
        )
        .select("EVI")
    )
    scale_factor = 0.0001
    evi_2014 = (
        evi_collection.filterDate(
            f"{config.science.base_year}-01-01", f"{config.science.base_year}-12-31"
        )
        .mean()
        .clip(aoi)
        .multiply(scale_factor)
    )
    evi_2020 = (
        evi_collection.filterDate(
            f"{config.science.projection_base_year}-01-01",
            f"{config.science.projection_base_year}-12-31",
        )
        .mean()
        .clip(aoi)
        .multiply(scale_factor)
    )

    def add_time_band(image):
        year = ee.Number(image.date().get("year")).subtract(2014)
        year_band = ee.Image.constant(year).rename("time").toFloat()
        return image.addBands(year_band)

    evi_with_time = evi_collection.map(add_time_band)
    evi_slope = (
        evi_with_time.select(["time", "EVI"])
        .reduce(ee.Reducer.linearFit())
        .select("scale")
        .multiply(scale_factor)
        .clip(aoi)
    )

    task_specs = [
        {"image": agb_2014, "name": "AGB_2014_500m"},
        {"image": agb_2020, "name": "AGB_2020_500m"},
        {"image": evi_2014, "name": "EVI_mean_2014_500m"},
        {"image": evi_2020, "name": "EVI_mean_2020_500m"},
        {"image": evi_slope, "name": "EVI_slope_2014_2020_500m"},
    ]

    tasks: list[dict[str, str]] = []
    for spec in task_specs:
        task = ee.batch.Export.image.toDrive(
            image=spec["image"],
            description=spec["name"],
            folder=config.gee.export_folder_agb_evi,
            fileNamePrefix=spec["name"],
            region=aoi.geometry(),
            scale=modis_scale,
            crs=modis_projection.crs().getInfo(),
            maxPixels=1e10,
        )
        task.start()
        tasks.append({"name": spec["name"], "task_id": task.id})
    return tasks


def start_npp_exports(config: AppConfig) -> list[dict[str, str]]:
    ee = _initialize_earth_engine()
    aoi = _bhutan_aoi(ee, config)
    lcmp = ee.FeatureCollection(config.gee.lcmp_asset)
    forest_mask = ee.Image(0).toByte().paint(lcmp, 1)
    modis_projection = ee.ImageCollection(config.gee.modis_npp_collection).first().projection()
    modis_scale = config.gee.modis_scale

    npp_collection = (
        ee.ImageCollection(config.gee.modis_npp_collection)
        .filterDate(
            f"{config.science.base_year}-01-01",
            f"{config.science.target_year}-12-31",
        )
        .select("Npp")
    )

    def process_year(year: int):
        annual = npp_collection.filter(ee.Filter.calendarRange(year, year, "year")).first()
        return (
            annual.multiply(0.0001)
            .multiply(1000)
            .rename("NPP_gC_m2_yr")
            .updateMask(forest_mask)
            .clip(aoi)
        )

    tasks: list[dict[str, str]] = []
    for year in range(config.science.base_year, config.science.target_year + 1):
        image = process_year(year)
        task = ee.batch.Export.image.toDrive(
            image=image,
            description=f"NPP_Bhutan_{year}",
            folder=config.gee.export_folder_npp,
            fileNamePrefix=f"NPP_Bhutan_{year}",
            region=aoi.geometry(),
            scale=modis_scale,
            crs=modis_projection.crs().getInfo(),
            maxPixels=1e10,
        )
        task.start()
        tasks.append({"name": f"NPP_Bhutan_{year}", "task_id": task.id})
    return tasks
