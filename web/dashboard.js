(() => {
  "use strict";

  const state = {
    apiKey: "",
    sensors: [],
    readings: [],
    totalReadings: 0,
    heatSurface: null,
  };

  const byId = (id) => document.getElementById(id);
  const statusNode = byId("status-message");
  const connectionLabel = byId("connection-label");
  const connectionDot = document.querySelector(".service-dot");

  function setStatus(message, kind = "") {
    statusNode.textContent = message;
    statusNode.className = ("status-message " + kind).trim();
  }

  function setConnected(connected) {
    connectionLabel.textContent = connected ? "Connected" : "Not connected";
    connectionDot.classList.toggle("connected", connected);
  }

  async function apiRequest(path, options = {}) {
    if (!state.apiKey) throw new Error("Connect to the API before requesting data.");
    const headers = new Headers(options.headers || {});
    headers.set("X-API-Key", state.apiKey);
    if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    const response = await fetch(path, { ...options, headers });
    const bodyText = await response.text();
    let payload = null;
    if (bodyText) {
      try {
        payload = JSON.parse(bodyText);
      } catch {
        throw new Error("Server returned an unexpected response (" + response.status + ").");
      }
    }
    if (!response.ok) {
      const detail = payload && payload.detail ? payload.detail : "Request failed (" + response.status + ").";
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return payload;
  }

  function addCell(row, value, className = "") {
    const cell = document.createElement("td");
    cell.textContent = value == null || value === "" ? "—" : String(value);
    if (className) cell.className = className;
    row.appendChild(cell);
    return cell;
  }

  function addEmptyRow(target, columns, message) {
    target.replaceChildren();
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = columns;
    cell.className = "empty-cell";
    cell.textContent = message;
    row.appendChild(cell);
    target.appendChild(row);
  }

  function renderSensors() {
    const body = byId("sensor-table");
    if (!state.sensors.length) {
      addEmptyRow(body, 5, "No sensors are registered yet.");
      return;
    }
    body.replaceChildren();
    for (const sensor of state.sensors) {
      const row = document.createElement("tr");
      const nameCell = document.createElement("td");
      const name = document.createElement("span");
      name.className = "sensor-name";
      name.textContent = sensor.display_name || sensor.sensor_id;
      const id = document.createElement("span");
      id.className = "secondary-text";
      id.textContent = sensor.sensor_id;
      nameCell.append(name, id);
      row.appendChild(nameCell);
      addCell(row, sensor.site_type);
      addCell(row, Number(sensor.latitude).toFixed(4) + ", " + Number(sensor.longitude).toFixed(4));
      const statusCell = document.createElement("td");
      const status = document.createElement("span");
      status.className = "status-pill " + (sensor.is_active ? "status-active" : "status-inactive");
      status.textContent = sensor.is_active ? "Active" : "Inactive";
      statusCell.appendChild(status);
      row.appendChild(statusCell);
      const actionCell = document.createElement("td");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button button-secondary button-small";
      button.textContent = sensor.is_active ? "Deactivate" : "Activate";
      button.addEventListener("click", () => toggleSensor(sensor));
      actionCell.appendChild(button);
      row.appendChild(actionCell);
      body.appendChild(row);
    }
  }

  function renderSensorOptions() {
    const readingSelect = byId("reading-sensor");
    const historySelect = byId("history-sensor");
    const selectedReading = readingSelect.value;
    const selectedHistory = historySelect.value;
    readingSelect.replaceChildren();
    historySelect.replaceChildren();
    readingSelect.add(new Option("Choose an active sensor", ""));
    historySelect.add(new Option("All sensors", ""));
    for (const sensor of state.sensors) {
      if (sensor.is_active) {
        readingSelect.add(new Option(
          (sensor.display_name || sensor.sensor_id) + " (" + sensor.sensor_id + ")",
          sensor.sensor_id,
        ));
      }
      historySelect.add(new Option(
        (sensor.display_name || sensor.sensor_id) + " (" + sensor.sensor_id + ")",
        sensor.sensor_id,
      ));
    }
    if (state.sensors.some((sensor) => sensor.sensor_id === selectedReading && sensor.is_active)) {
      readingSelect.value = selectedReading;
    }
    if (state.sensors.some((sensor) => sensor.sensor_id === selectedHistory)) {
      historySelect.value = selectedHistory;
    }
  }

  function formatTimestamp(value) {
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return value;
    return parsed.toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: "UTC",
    }) + " UTC";
  }

  function renderReadings() {
    const body = byId("reading-table");
    if (!state.readings.length) {
      addEmptyRow(body, 6, "No observations match the current query.");
    } else {
      body.replaceChildren();
      for (const reading of state.readings) {
        const row = document.createElement("tr");
        addCell(row, formatTimestamp(reading.observed_at));
        addCell(row, reading.sensor_id);
        addCell(row, Number(reading.air_temp_c).toFixed(1));
        addCell(row, Number(reading.relative_humidity_pct).toFixed(0) + "%");
        addCell(row, Number(reading.heat_index_c).toFixed(1));
        const riskCell = document.createElement("td");
        const risk = document.createElement("span");
        risk.className = "risk-pill risk-" + reading.heat_risk;
        risk.textContent = reading.heat_risk.replaceAll("_", " ");
        riskCell.appendChild(risk);
        row.appendChild(riskCell);
        body.appendChild(row);
      }
    }
    byId("reading-page-note").textContent =
      "Showing " + state.readings.length + " of " + state.totalReadings +
      " matching observations (maximum 100 per query).";
  }

  function renderStats() {
    const active = state.sensors.filter((sensor) => sensor.is_active).length;
    byId("stat-sensors").textContent = state.sensors.length;
    byId("stat-active").textContent = active;
    byId("stat-readings").textContent = state.totalReadings;
    byId("stat-sensor-foot").textContent = (state.sensors.length - active) + " inactive";
    if (!state.readings.length) {
      byId("stat-heat").textContent = "—";
      byId("stat-heat-foot").textContent = "No observations loaded";
    } else {
      const latest = state.readings[0];
      byId("stat-heat").textContent = Number(latest.heat_index_c).toFixed(1) + "°C";
      byId("stat-heat-foot").textContent =
        latest.sensor_id + " · " + latest.heat_risk.replaceAll("_", " ");
    }
  }

  function renderMapLegend() {
    const legend = byId("map-legend");
    legend.replaceChildren();
    const entries = [
      ["urban", "#ff6470"],
      ["rural/reference", "#4ea6ff"],
      ["suburban", "#efbd60"],
    ];
    for (const entry of entries) {
      const item = document.createElement("span");
      item.className = "legend-item";
      const swatch = document.createElement("span");
      swatch.className = "legend-swatch";
      swatch.style.backgroundColor = entry[1];
      const label = document.createElement("span");
      label.textContent = entry[0];
      item.append(swatch, label);
      legend.appendChild(item);
    }
  }

  function drawCanvas(canvas, draw) {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(320, rect.width);
    const height = Math.max(180, rect.height);
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    const context = canvas.getContext("2d");
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, width, height);
    draw(context, width, height);
  }

  function drawCoordinatePlot() {
    const canvas = byId("sensor-map");
    drawCanvas(canvas, (ctx, width, height) => {
      const left = 54, right = 18, top = 20, bottom = 42;
      const plotWidth = width - left - right;
      const plotHeight = height - top - bottom;
      ctx.font = "11px system-ui";
      ctx.lineWidth = 1;
      ctx.strokeStyle = "rgba(126, 150, 183, .22)";
      ctx.fillStyle = "#91a4c1";
      for (let i = 0; i <= 4; i += 1) {
        const x = left + (plotWidth * i / 4);
        const y = top + (plotHeight * i / 4);
        ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, top + plotHeight); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(left + plotWidth, y); ctx.stroke();
      }
      if (!state.sensors.length) {
        ctx.fillStyle = "#9eacc3";
        ctx.textAlign = "center";
        ctx.fillText("Register sensors to see their coordinate positions.", width / 2, height / 2);
        return;
      }
      const lats = state.sensors.map((sensor) => Number(sensor.latitude));
      const lons = state.sensors.map((sensor) => Number(sensor.longitude));
      let minLat = Math.min(...lats), maxLat = Math.max(...lats);
      let minLon = Math.min(...lons), maxLon = Math.max(...lons);
      if (maxLat - minLat < 0.01) { minLat -= 0.01; maxLat += 0.01; }
      if (maxLon - minLon < 0.01) { minLon -= 0.01; maxLon += 0.01; }
      const latRange = maxLat - minLat, lonRange = maxLon - minLon;
      minLat -= latRange * 0.12; maxLat += latRange * 0.12;
      minLon -= lonRange * 0.12; maxLon += lonRange * 0.12;
      const x = (longitude) => left + ((longitude - minLon) / (maxLon - minLon)) * plotWidth;
      const y = (latitude) => top + (1 - (latitude - minLat) / (maxLat - minLat)) * plotHeight;
      ctx.textAlign = "center";
      ctx.fillStyle = "#91a4c1";
      ctx.fillText("Longitude", left + plotWidth / 2, height - 8);
      ctx.save();
      ctx.translate(13, top + plotHeight / 2);
      ctx.rotate(-Math.PI / 2);
      ctx.fillText("Latitude", 0, 0);
      ctx.restore();
      for (const sensor of state.sensors) {
        const px = x(Number(sensor.longitude));
        const py = y(Number(sensor.latitude));
        const color = sensor.site_type === "urban" ? "#ff6470"
          : sensor.site_type === "rural" || sensor.site_type === "reference" ? "#4ea6ff"
          : "#efbd60";
        ctx.globalAlpha = sensor.is_active ? 1 : 0.45;
        ctx.fillStyle = color;
        ctx.beginPath(); ctx.arc(px, py, 6, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = "#0a1020"; ctx.lineWidth = 2; ctx.stroke();
        ctx.font = "10px system-ui";
        ctx.textAlign = "left";
        ctx.fillStyle = "#eaf1fc";
        ctx.fillText(sensor.sensor_id, px + 9, py - 8);
      }
      ctx.globalAlpha = 1;
    });
    renderMapLegend();
  }

  function heatSurfaceColor(value, minimum, maximum) {
    const span = Math.max(0.001, maximum - minimum);
    const ratio = Math.max(0, Math.min(1, (value - minimum) / span));
    const low = [49, 124, 214];
    const middle = [244, 190, 90];
    const high = [226, 75, 82];
    const first = ratio < 0.5 ? low : middle;
    const second = ratio < 0.5 ? middle : high;
    const local = ratio < 0.5 ? ratio * 2 : (ratio - 0.5) * 2;
    const channel = (index) => Math.round(first[index] + (second[index] - first[index]) * local);
    return "rgb(" + channel(0) + "," + channel(1) + "," + channel(2) + ")";
  }

  function drawHeatSurface() {
    const canvas = byId("heat-surface");
    drawCanvas(canvas, (ctx, width, height) => {
      const result = state.heatSurface;
      if (!result || !result.surface) {
        ctx.fillStyle = "#9eacc3";
        ctx.font = "12px system-ui";
        ctx.textAlign = "center";
        ctx.fillText("Build a surface when at least three active sensors have recent readings.", width / 2, height / 2);
        return;
      }
      const surface = result.surface;
      const grid = surface.grid_heat_index_c || [];
      if (!grid.length || !grid[0].length) {
        ctx.fillStyle = "#9eacc3";
        ctx.font = "12px system-ui";
        ctx.textAlign = "center";
        ctx.fillText("No interpolated grid was returned.", width / 2, height / 2);
        return;
      }
      const rows = grid.length;
      const columns = grid[0].length;
      const cellWidth = width / columns;
      const cellHeight = height / rows;
      for (let row = 0; row < rows; row += 1) {
        for (let column = 0; column < columns; column += 1) {
          ctx.fillStyle = heatSurfaceColor(
            Number(grid[row][column]),
            Number(surface.min_heat_index_c),
            Number(surface.max_heat_index_c),
          );
          ctx.fillRect(column * cellWidth, row * cellHeight, cellWidth + 1, cellHeight + 1);
        }
      }
      ctx.strokeStyle = "rgba(9, 16, 32, .25)";
      ctx.lineWidth = 0.7;
      for (let row = 0; row <= rows; row += 1) {
        const y = row * cellHeight;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();
      }
      for (let column = 0; column <= columns; column += 1) {
        const x = column * cellWidth;
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, height);
        ctx.stroke();
      }
      const bounds = surface.bounds;
      const latSpan = Number(bounds.max_latitude) - Number(bounds.min_latitude);
      const lonSpan = Number(bounds.max_longitude) - Number(bounds.min_longitude);
      if (latSpan > 0 && lonSpan > 0) {
        for (const source of result.sources || []) {
          const x = ((Number(source.longitude) - Number(bounds.min_longitude)) / lonSpan) * width;
          const y = ((Number(bounds.max_latitude) - Number(source.latitude)) / latSpan) * height;
          ctx.fillStyle = "#07101e";
          ctx.strokeStyle = "#ffffff";
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.arc(x, y, 5.5, 0, Math.PI * 2);
          ctx.fill();
          ctx.stroke();
        }
      }
      ctx.fillStyle = "rgba(7, 16, 30, .78)";
      ctx.fillRect(8, 8, 152, 24);
      ctx.fillStyle = "#ffffff";
      ctx.font = "11px system-ui";
      ctx.textAlign = "left";
      ctx.fillText(
        Number(surface.min_heat_index_c).toFixed(1) + "°C to " +
        Number(surface.max_heat_index_c).toFixed(1) + "°C",
        16,
        24,
      );
    });
  }

  async function loadHeatSurface() {
    const note = byId("heat-surface-note");
    const requestedTime = byId("heatmap-at").value;
    const fallbackTime = state.readings.length ? state.readings[0].observed_at : "";
    const date = new Date(requestedTime || fallbackTime);
    if (!fallbackTime && !requestedTime) {
      state.heatSurface = null;
      note.textContent = "Load observations before requesting a spatial surface.";
      drawHeatSurface();
      return;
    }
    if (Number.isNaN(date.getTime())) {
      note.textContent = "Enter a valid time for the spatial surface.";
      return;
    }
    const parameters = new URLSearchParams({
      at: date.toISOString(),
      window_minutes: byId("heatmap-window").value,
      resolution: "16",
      power: "2",
    });
    note.textContent = "Calculating inverse-distance-weighted surface…";
    try {
      const result = await apiRequest("/api/v1/heatmap?" + parameters.toString());
      state.heatSurface = result;
      const min = Number(result.surface.min_heat_index_c).toFixed(1);
      const max = Number(result.surface.max_heat_index_c).toFixed(1);
      note.textContent =
        result.source_count + " active sensors · " + result.window_minutes +
        "-minute window · " + result.surface.resolution + "×" +
        result.surface.resolution + " IDW grid · estimated range " +
        min + "–" + max + "°C. Not a measured heat map.";
    } catch (error) {
      state.heatSurface = null;
      note.textContent = "Spatial surface unavailable: " + error.message;
    }
    drawHeatSurface();
  }

  function drawHeatChart() {
    const canvas = byId("heat-chart");
    drawCanvas(canvas, (ctx, width, height) => {
      const sensorId = byId("history-sensor").value;
      const points = state.readings
        .filter((reading) => !sensorId || reading.sensor_id === sensorId)
        .slice()
        .sort((a, b) => new Date(a.observed_at) - new Date(b.observed_at));
      const left = 42, right = 18, top = 18, bottom = 34;
      const plotWidth = width - left - right;
      const plotHeight = height - top - bottom;
      ctx.font = "11px system-ui";
      ctx.strokeStyle = "rgba(126, 150, 183, .22)";
      ctx.fillStyle = "#91a4c1";
      ctx.textAlign = "right";
      for (let i = 0; i <= 4; i += 1) {
        const y = top + plotHeight * i / 4;
        ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(left + plotWidth, y); ctx.stroke();
      }
      if (!points.length) {
        ctx.textAlign = "center";
        ctx.fillStyle = "#9eacc3";
        ctx.fillText("No heat-index observations to plot.", width / 2, height / 2);
        return;
      }
      const values = points.map((point) => Number(point.heat_index_c));
      let minValue = Math.min(...values), maxValue = Math.max(...values);
      if (maxValue - minValue < 1) { minValue -= 1; maxValue += 1; }
      const valueRange = maxValue - minValue;
      minValue -= valueRange * 0.12;
      maxValue += valueRange * 0.12;
      const minTime = new Date(points[0].observed_at).getTime();
      const maxTime = new Date(points[points.length - 1].observed_at).getTime();
      const x = (value, index) => maxTime === minTime
        ? left + plotWidth * (index / Math.max(1, points.length - 1))
        : left + ((new Date(value).getTime() - minTime) / (maxTime - minTime)) * plotWidth;
      const y = (value) => top + (1 - (value - minValue) / (maxValue - minValue)) * plotHeight;
      ctx.strokeStyle = "#ff6470";
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      points.forEach((point, index) => {
        const px = x(point.observed_at, index), py = y(Number(point.heat_index_c));
        if (index === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      });
      ctx.stroke();
      points.forEach((point, index) => {
        const px = x(point.observed_at, index), py = y(Number(point.heat_index_c));
        ctx.fillStyle = "#ffd6d9";
        ctx.beginPath(); ctx.arc(px, py, 3.5, 0, Math.PI * 2); ctx.fill();
      });
      ctx.textAlign = "right";
      ctx.fillStyle = "#91a4c1";
      ctx.fillText(maxValue.toFixed(1) + "°C", left - 6, top + 4);
      ctx.fillText(minValue.toFixed(1) + "°C", left - 6, top + plotHeight);
    });
  }

  async function refreshDashboard() {
    setStatus("Loading sensors and latest observations…");
    const results = await Promise.all([
      apiRequest("/api/v1/sensors?limit=100"),
      apiRequest("/api/v1/readings?limit=100"),
    ]);
    state.sensors = results[0].items;
    state.readings = results[1].items;
    state.totalReadings = results[1].total;
    renderSensors();
    renderSensorOptions();
    renderReadings();
    renderStats();
    drawCoordinatePlot();
    drawHeatChart();
    await loadHeatSurface();
    setConnected(true);
    setStatus("Connected. Dashboard data is current.", "success");
  }

  async function toggleSensor(sensor) {
    try {
      await apiRequest("/api/v1/sensors/" + encodeURIComponent(sensor.sensor_id), {
        method: "PATCH",
        body: JSON.stringify({ is_active: !sensor.is_active }),
      });
      await refreshDashboard();
    } catch (error) {
      setStatus(error.message, "error");
    }
  }

  byId("connect-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    state.apiKey = byId("api-key").value.trim();
    if (state.apiKey.length < 32) {
      setConnected(false);
      setStatus("The API key must contain at least 32 characters.", "error");
      return;
    }
    try {
      await refreshDashboard();
    } catch (error) {
      setConnected(false);
      setStatus(error.message, "error");
    }
  });

  byId("refresh-button").addEventListener("click", async () => {
    try {
      await refreshDashboard();
    } catch (error) {
      setStatus(error.message, "error");
      setConnected(false);
    }
  });

  byId("sensor-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const payload = {
      sensor_id: String(form.get("sensor_id")).trim(),
      display_name: String(form.get("display_name") || "").trim() || null,
      site_type: String(form.get("site_type")),
      latitude: Number(form.get("latitude")),
      longitude: Number(form.get("longitude")),
    };
    try {
      await apiRequest("/api/v1/sensors", { method: "POST", body: JSON.stringify(payload) });
      formElement.reset();
      await refreshDashboard();
      setStatus("Sensor registered successfully.", "success");
    } catch (error) {
      setStatus(error.message, "error");
    }
  });

  byId("reading-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const parsedTime = new Date(String(form.get("observed_at")));
    if (Number.isNaN(parsedTime.getTime())) {
      setStatus("Enter a valid observation time.", "error");
      return;
    }
    const payload = {
      sensor_id: String(form.get("sensor_id")),
      observed_at: parsedTime.toISOString(),
      air_temp_c: Number(form.get("air_temp_c")),
      relative_humidity_pct: Number(form.get("relative_humidity_pct")),
    };
    if (String(form.get("surface_temp_c")) !== "") payload.surface_temp_c = Number(form.get("surface_temp_c"));
    if (String(form.get("wind_speed_m_s")) !== "") payload.wind_speed_m_s = Number(form.get("wind_speed_m_s"));
    try {
      await apiRequest("/api/v1/readings", { method: "POST", body: JSON.stringify(payload) });
      await refreshDashboard();
      setStatus("Observation stored and heat index calculated.", "success");
    } catch (error) {
      setStatus(error.message, "error");
    }
  });

  byId("heatmap-button").addEventListener("click", async () => {
    await loadHeatSurface();
  });

  byId("history-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const params = new URLSearchParams({ limit: "100" });
    const sensorId = byId("history-sensor").value;
    if (sensorId) params.set("sensor_id", sensorId);
    for (const fieldId of ["history-since", "history-until"]) {
      const value = byId(fieldId).value;
      if (value) {
        const parsed = new Date(value);
        if (Number.isNaN(parsed.getTime())) {
          setStatus("Enter valid history filter dates.", "error");
          return;
        }
        params.set(fieldId === "history-since" ? "since" : "until", parsed.toISOString());
      }
    }
    try {
      const page = await apiRequest("/api/v1/readings?" + params.toString());
      state.readings = page.items;
      state.totalReadings = page.total;
      renderReadings();
      renderStats();
      drawHeatChart();
      setStatus("Observation history updated.", "success");
    } catch (error) {
      setStatus(error.message, "error");
    }
  });

  window.addEventListener("resize", () => {
    drawCoordinatePlot();
    drawHeatChart();
    drawHeatSurface();
  });

  drawCoordinatePlot();
  drawHeatChart();
  drawHeatSurface();
})();
