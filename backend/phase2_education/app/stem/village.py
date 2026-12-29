"""Science in my village: eight rural-life topics with three explanation levels,
learning-estimate calculators and one check question each.

Topic text and calculator ideas come from the team's STEMVERSE-NOVEXA project. Calculators use
fixed formulas, never AI, and every result is a learning estimate, not engineering advice.
"""

TOPICS = {
    "Irrigation and water flow": {
        "icon": "💧", "subject": "Physics + Environmental Science",
        "beginner": "Water moves from a higher place to a lower place. A pump uses energy to move water to fields that are higher than the source.",
        "student": "A pump converts electrical or mechanical energy into the pressure and kinetic energy of flowing water. Pipe width, friction, height difference and pump power affect the flow rate.",
        "advanced": "For an ideal incompressible flow, continuity gives A₁v₁ = A₂v₂. Pump head must overcome static lift and friction losses. Hydraulic power is approximately P = ρgQH, where Q is volume flow rate and H is total head.",
        "example": "A farmer uses a pump to lift water from a well into an overhead tank, then lets gravity carry it through pipes to the crop rows.",
        "activity": "Change the height the pump must lift water and observe how the useful water output changes in this simplified model.",
    },
    "Solar energy on farms": {
        "icon": "☀️", "subject": "Physics + Energy",
        "beginner": "A solar panel changes sunlight into electricity. That electricity can run lights, charge a battery or power a water pump.",
        "student": "Photovoltaic cells use light to free charge carriers in a semiconductor. The panel produces direct current (DC); an inverter can convert it to alternating current (AC).", 
        "advanced": "Electrical output is P = VI. Real output depends on irradiance, cell temperature, orientation, shading and conversion losses. A battery stores energy; charge controllers help protect it.",
        "example": "A solar pump can move water during sunny hours. A storage tank can hold water for later irrigation, reducing the need for a battery in some systems.",
        "activity": "Adjust sunlight intensity and panel area to estimate electrical output. This is an educational estimate, not a system-sizing tool.",
    },
    "Rainwater harvesting": {
        "icon": "🌧️", "subject": "Environmental Science + Maths",
        "beginner": "Rainwater harvesting collects rain from roofs or open surfaces and stores it or allows it to soak into the ground.",
        "student": "A roof, gutter, filter and storage tank form a collection system. The amount collected depends on rainfall, roof area and collection efficiency.",
        "advanced": "A first estimate is V = R × A × C, where R is rainfall depth in metres, A is catchment area in square metres and C is a runoff coefficient. The result is cubic metres before storage and overflow losses.",
        "example": "A school can collect roof runoff in a covered tank for suitable non-drinking uses after appropriate filtration and safety checks.",
        "activity": "Estimate collected rainwater by changing rainfall, roof area and collection efficiency.",
    },
    "Biogas from organic waste": {
        "icon": "♻️", "subject": "Biology + Chemistry",
        "beginner": "Tiny living organisms can break down animal dung and plant waste without oxygen. This process can produce biogas.",
        "student": "Anaerobic digestion happens in an oxygen-free digester. Microorganisms break complex organic matter into simpler compounds; the gas mixture often contains methane and carbon dioxide.",
        "advanced": "Digestion proceeds through hydrolysis, acidogenesis, acetogenesis and methanogenesis. Gas yield depends on feedstock, temperature, pH, retention time and digester operation.",
        "example": "A properly designed biogas plant can use cattle dung and suitable organic waste. The remaining slurry may be used as a soil amendment when safely managed.",
        "activity": "Explore the stages of anaerobic digestion. Never open or experiment with a real gas digester without trained adult supervision.",
    },
    "Water pumps and electricity": {
        "icon": "⚡", "subject": "Physics",
        "beginner": "Electricity gives energy to a motor. The motor turns the pump, and the pump moves water.",
        "student": "An electric motor uses magnetic forces to create rotation. The pump transfers mechanical energy to water, increasing its pressure and flow.",
        "advanced": "Input electrical power is P = VI for DC (or an appropriate power-factor expression for AC). Hydraulic output is ρgQH. Efficiency is useful output power divided by input power.",
        "example": "A farmer can compare pump nameplate power, required lift and water demand before choosing equipment with a qualified technician.",
        "activity": "Compare estimated input and useful output power using a selected efficiency value.",
    },
    "Weather and climate": {
        "icon": "🌦️", "subject": "Earth Science + Data",
        "beginner": "Weather tells us what the air is like today. Climate describes usual weather patterns over many years.",
        "student": "Sunlight heats land and water differently. Temperature, air pressure, humidity and wind affect clouds and rainfall. Seasonal patterns influence farming decisions.",
        "advanced": "Uneven solar heating drives atmospheric circulation. Water vapour condenses when air cools to its dew point; latent heat release influences cloud development and storms.",
        "example": "Farmers use local forecasts and rainfall observations to plan sowing, irrigation and harvest activities.",
        "activity": "Record a week of temperature and rainfall observations and look for patterns. A short record is not enough to establish climate.",
    },
    "Farming technology": {
        "icon": "🚜", "subject": "Engineering + Data",
        "beginner": "Tools and machines help farmers do work with less effort. Sensors can measure things like soil moisture.",
        "student": "A soil-moisture sensor converts a physical property into an electrical signal. A controller can use the reading to support irrigation decisions.",
        "advanced": "Sensor calibration, placement, sampling frequency and uncertainty matter. Threshold-based control can reduce unnecessary watering, but decisions should include crop type, soil and local conditions.",
        "example": "A low-cost moisture indicator can help a learner compare dry and wet soil samples as a classroom activity.",
        "activity": "Explore how a moisture threshold could trigger an irrigation alert. The simulation does not control real equipment.",
    },
    "Electricity in the home": {
        "icon": "🔌", "subject": "Physics + Safety",
        "beginner": "Electric current is the flow of electric charge. A switch opens or closes a circuit so a device can turn off or on.",
        "student": "Voltage pushes charge through a circuit. Resistance limits current; for an ohmic component, V = IR. Electrical power is P = VI.",
        "advanced": "Series circuits share current and divide voltage; parallel branches share voltage and divide current. Fuses and breakers interrupt excessive current. Never handle exposed mains wiring.",
        "example": "A torch is a simple circuit: a cell, wires, a switch and a bulb or LED.",
        "activity": "Use the virtual circuit concepts in the Physics world. Do not build or modify mains-powered circuits as a student activity.",
    },
}


def _checks():
    return {
        "Rainwater harvesting": ("Which expression estimates collected rainwater?", ["Rainfall × area × collection efficiency", "Area ÷ rainfall", "Temperature × time"], 0, "Volume depends on rainfall depth, catchment area and collection efficiency."),
        "Solar energy on farms": ("What does a solar photovoltaic panel convert?", ["Sunlight into electrical energy", "Sound into heat", "Water into fuel"], 0, "Photovoltaic cells convert light energy into electrical energy."),
        "Irrigation and water flow": ("What does a pump mainly do in an irrigation system?", ["Adds energy to move water", "Creates water", "Removes gravity"], 0, "A pump adds energy to the water so it can flow where needed."),
        "Biogas from organic waste": ("Anaerobic digestion takes place…", ["Without oxygen", "Only in sunlight", "Inside a freezer"], 0, "Anaerobic means in the absence of oxygen."),
        "Water pumps and electricity": ("Which formula gives electrical power in a simple DC circuit?", ["P = VI", "P = mgh", "P = F/A"], 0, "Electrical power is voltage multiplied by current."),
        "Weather and climate": ("Climate describes…", ["Long-term weather patterns", "Only today's temperature", "A single rain shower"], 0, "Climate is assessed over long periods, not one day's weather."),
        "Farming technology": ("A soil-moisture sensor measures…", ["Water content or wetness of soil", "Wind direction only", "The age of a plant"], 0, "Soil-moisture sensors help estimate how wet the soil is."),
        "Electricity in the home": ("What protects a circuit by interrupting excessive current?", ["A fuse or circuit breaker", "A plastic ruler", "A water bottle"], 0, "Fuses and breakers are protective devices. Never handle exposed mains wiring."),
    }


CHECKS = _checks()

G = 9.81

# Calculator definitions: inputs (name, label, min, max, default, step, unit).
CALCULATORS = {
    "Rainwater harvesting": dict(
        inputs=[("rain", "Rainfall", 10, 300, 80, 1, "mm"), ("area", "Roof area", 10, 300, 100, 1, "m²"),
                ("eff", "Collection efficiency", 30, 95, 75, 1, "%")],
        formula="Water collected (litres) = rainfall (m) × roof area (m²) × efficiency × 1000"),
    "Solar energy on farms": dict(
        inputs=[("irradiance", "Sunlight level", 100, 1000, 800, 50, "W/m²"), ("panel_area", "Panel area", 1, 20, 4, 1, "m²"),
                ("efficiency", "Panel efficiency", 5, 25, 18, 1, "%")],
        formula="Power (W) = sunlight (W/m²) × panel area (m²) × efficiency"),
    "Irrigation and water flow": dict(
        inputs=[("flow", "Flow rate", 5, 100, 30, 1, "litres/minute"), ("lift", "Water lift", 1, 30, 8, 1, "m"),
                ("efficiency", "Pump efficiency", 20, 85, 60, 1, "%")],
        formula="Hydraulic power (W) = ρ × g × Q × H; input power = hydraulic power ÷ efficiency"),
    "Water pumps and electricity": dict(
        inputs=[("voltage", "Supply voltage", 6, 240, 12, 1, "V"), ("current", "Current", 1, 20, 3, 1, "A"),
                ("efficiency", "Useful output efficiency", 20, 95, 70, 1, "%")],
        formula="Input power P = V × I; useful output = P × efficiency"),
    "Electricity in the home": dict(
        inputs=[("watts", "Appliance power", 5, 2000, 60, 5, "W"), ("hours", "Hours used per day", 0.5, 24, 5, 0.5, "h"),
                ("days", "Days", 1, 31, 30, 1, "days"), ("tariff", "Tariff per unit", 0, 15, 6, 0.5, "₹/kWh")],
        formula="Units (kWh) = watts × hours × days ÷ 1000; cost = units × tariff"),
}


def calculate(topic: str, values: dict) -> dict:
    """Return {'results': [(label, value, unit)], 'formula': str}. Raises KeyError/ValueError on bad input."""
    spec = CALCULATORS[topic]
    v = {}
    for name, label, lo, hi, default, step, unit in spec["inputs"]:
        x = float(values.get(name, default))
        if not (lo <= x <= hi):
            raise ValueError(f"{label} must be between {lo} and {hi} {unit}.")
        v[name] = x
    if topic == "Rainwater harvesting":
        litres = v["rain"] / 1000 * v["area"] * v["eff"] / 100 * 1000
        res = [("Water collected", litres, "litres"), ("Same in cubic metres", litres / 1000, "m³")]
    elif topic == "Solar energy on farms":
        watts = v["irradiance"] * v["panel_area"] * v["efficiency"] / 100
        res = [("Electrical output", watts, "W"), ("Energy in 5 sunny hours", watts * 5 / 1000, "kWh")]
    elif topic == "Irrigation and water flow":
        hydraulic = 1000 * G * (v["flow"] / 60000) * v["lift"]
        res = [("Useful hydraulic power", hydraulic, "W"), ("Pump input power needed", hydraulic / (v["efficiency"] / 100), "W")]
    elif topic == "Water pumps and electricity":
        p = v["voltage"] * v["current"]
        res = [("Input power", p, "W"), ("Useful output power", p * v["efficiency"] / 100, "W"),
               ("Power lost as heat and sound", p * (1 - v["efficiency"] / 100), "W")]
    else:  # Electricity in the home
        units = v["watts"] * v["hours"] * v["days"] / 1000
        res = [("Energy used", units, "kWh (units)"), ("Approximate cost", units * v["tariff"], "₹")]
    return dict(results=[dict(label=l, value=round(x, 3), unit=u) for l, x, u in res], formula=spec["formula"])
