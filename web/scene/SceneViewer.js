export function createSceneViewer(C) {
  const viewer = new C.Viewer('viewer', {baseLayer:false,baseLayerPicker:false,geocoder:false,
    homeButton:false,sceneModePicker:false,navigationHelpButton:false,animation:false,timeline:true,
    terrainProvider:new C.EllipsoidTerrainProvider()});
  viewer.scene.globe.baseColor=C.Color.fromCssColorString('#263f45');
  return viewer;
}
