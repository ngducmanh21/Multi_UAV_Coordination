export function createSceneViewer(C, { container = "viewer", campus = false } = {}) {
  const viewer = new C.Viewer(container, {
    ...(campus ? {globe: false} : {}),
    requestRenderMode: campus,
    maximumRenderTimeChange: 0,
    baseLayer: false,
    baseLayerPicker: false,
    geocoder: false,
    homeButton: false,
    sceneModePicker: false,
    navigationHelpButton: false,
    animation: false,
    timeline: false,
    fullscreenButton: false,
    infoBox: false,
    selectionIndicator: false,
    terrainProvider: new C.EllipsoidTerrainProvider(),
    skyBox: false,
    skyAtmosphere: false,
  });
  const scene = viewer.scene;
  scene.fog.enabled = false;
  scene.screenSpaceCameraController.minimumZoomDistance = campus ? 8 : 60;
  if (campus) {
    scene.backgroundColor = C.Color.fromCssColorString("#e3ebed");
    scene.postProcessStages.fxaa.enabled = true;
    scene.screenSpaceCameraController.maximumZoomDistance = 2200;
    scene.light = new C.DirectionalLight({
      direction: new C.Cartesian3(-1, -0.6, -0.8),
      intensity: 1.9,
    });
    // Bound drawing-buffer cost on high-DPI displays. HTML remains at native resolution.
    viewer.resolutionScale = Math.min(devicePixelRatio || 1, 1.25);
  } else {
    scene.backgroundColor = C.Color.fromCssColorString("#a8c7da");
    scene.globe.baseColor = C.Color.fromCssColorString("#607d58");
    scene.globe.showGroundAtmosphere = false;
    viewer.resolutionScale = Math.min(devicePixelRatio || 1, 1.5);
  }
  return viewer;
}
