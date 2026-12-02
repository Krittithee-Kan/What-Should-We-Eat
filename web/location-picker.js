// Small map in the Manage Restaurant form: click to drop a pin, drag it to fine-tune.
// The pin and the latitude/longitude boxes always show the same place.
const CAMPUS = { latitude: 13.79437473, longitude: 100.32180011 };
const RADIUS_KM = 10;
const PIN_COLOR = '#8a3f60';

function distanceKm(a, b) {
  const rad = (degrees) => degrees * Math.PI / 180;
  const h = Math.sin(rad(b.latitude - a.latitude) / 2) ** 2
    + Math.cos(rad(a.latitude)) * Math.cos(rad(b.latitude)) * Math.sin(rad(b.longitude - a.longitude) / 2) ** 2;
  return 6371.0088 * 2 * Math.asin(Math.min(1, Math.sqrt(h)));
}

function boundary() {
  // A circle showing the 10 km area restaurants must be inside.
  const points = [];
  for (let step = 0; step <= 64; step += 1) {
    const angle = (step / 64) * 2 * Math.PI;
    const dLat = (RADIUS_KM / 111.32) * Math.cos(angle);
    const dLng = (RADIUS_KM / (111.32 * Math.cos(CAMPUS.latitude * Math.PI / 180))) * Math.sin(angle);
    points.push([CAMPUS.longitude + dLng, CAMPUS.latitude + dLat]);
  }
  return { type: 'Feature', geometry: { type: 'Polygon', coordinates: [points] }, properties: {} };
}

export function locationPicker({ container, latitude, longitude, status, gpsButton, manual, isBusy = () => false }) {
  let map = null;
  let marker = null;
  let failed = false;

  const read = () => {
    const lat = Number(latitude.value), lng = Number(longitude.value);
    if (latitude.value.trim() === '' || longitude.value.trim() === '' || !Number.isFinite(lat) || !Number.isFinite(lng)
        || lat < -90 || lat > 90 || lng < -180 || lng > 180) return null;
    return { latitude: lat, longitude: lng };
  };

  function describe() {
    const point = read();
    status.classList.remove('outside');
    if (!point) {
      status.textContent = failed ? 'Map could not load. Type the coordinates below.' : 'No pin yet. Click the map where the restaurant is.';
      return;
    }
    const km = distanceKm(CAMPUS, point);
    if (km > RADIUS_KM) {
      status.classList.add('outside');
      status.textContent = `This pin is ${km.toFixed(1)} km from campus. Restaurants must be within ${RADIUS_KM} km.`;
    } else {
      status.textContent = `Pinned · ${km.toFixed(2)} km from campus · ${point.latitude.toFixed(6)}, ${point.longitude.toFixed(6)}`;
    }
  }

  function placeMarker(point) {
    if (!map) return;
    if (!point) { marker?.remove(); marker = null; return; }
    if (!marker) {
      marker = new maplibregl.Marker({ color: PIN_COLOR, draggable: true });
      marker.on('dragend', () => {
        const { lat, lng } = marker.getLngLat();
        write({ latitude: lat, longitude: lng });
      });
    }
    marker.setLngLat([point.longitude, point.latitude]).addTo(map);
  }

  function write(point) {
    latitude.value = point.latitude.toFixed(6);
    longitude.value = point.longitude.toFixed(6);
    placeMarker(point);
    describe();
  }

  function create() {
    if (map || failed) return;
    if (!window.maplibregl) { failed = true; manual.open = true; describe(); return; }
    const dark = document.body.classList.contains('dark');
    map = new maplibregl.Map({
      container,
      style: `https://tiles.openfreemap.org/styles/${dark ? 'dark' : 'liberty'}`,
      center: [CAMPUS.longitude, CAMPUS.latitude],
      zoom: 13.5,
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    map.on('load', () => {
      map.addSource('allowed-area', { type: 'geojson', data: boundary() });
      map.addLayer({ id: 'allowed-area-line', type: 'line', source: 'allowed-area',
        paint: { 'line-color': PIN_COLOR, 'line-width': 2, 'line-dasharray': [2, 2] } });
    });
    map.on('error', () => {
      if (!map.isStyleLoaded()) container.classList.add('tiles-missing');
    });
    map.on('click', (event) => {
      if (isBusy()) return;
      write({ latitude: event.lngLat.lat, longitude: event.lngLat.lng });
    });
  }

  // Typing in the boxes moves the pin too.
  [latitude, longitude].forEach((box) => box.addEventListener('input', () => {
    const point = read();
    placeMarker(point);
    if (point && map) map.easeTo({ center: [point.longitude, point.latitude] });
    describe();
  }));

  gpsButton.addEventListener('click', () => {
    if (!navigator.geolocation) { status.textContent = 'This browser cannot share your location.'; return; }
    status.textContent = 'Finding your location…';
    navigator.geolocation.getCurrentPosition((position) => {
      const point = { latitude: position.coords.latitude, longitude: position.coords.longitude };
      write(point);
      map?.flyTo({ center: [point.longitude, point.latitude], zoom: 17 });
    }, () => { describe(); status.textContent = 'Could not get your location. Click the map instead.'; },
    { enableHighAccuracy: true, timeout: 10000 });
  });

  return {
    // Call after the form is filled. Zooms to the saved pin, or to campus for a new restaurant.
    showFromInputs() {
      requestAnimationFrame(() => {
        create();
        if (!map) return;
        map.resize();
        const point = read();
        placeMarker(point);
        if (point) map.jumpTo({ center: [point.longitude, point.latitude], zoom: 16.5 });
        else map.jumpTo({ center: [CAMPUS.longitude, CAMPUS.latitude], zoom: 13.5 });
        describe();
      });
      describe();
    },
  };
}
