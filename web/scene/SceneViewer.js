export function createSceneViewer(C) {
  const viewer = new C.Viewer("viewer", {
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
  viewer.scene.globe.baseColor = C.Color.fromCssColorString("#607d58");
  viewer.scene.backgroundColor = C.Color.fromCssColorString("#a8c7da");
  viewer.scene.fog.enabled = false;
  viewer.scene.globe.showGroundAtmosphere = false;
  viewer.scene.screenSpaceCameraController.minimumZoomDistance = 60;
  viewer.resolutionScale = Math.min(devicePixelRatio, 1.5);
  return viewer;
}
