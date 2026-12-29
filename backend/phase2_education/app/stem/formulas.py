"""Formula library + step-by-step numerical solver (SymPy)."""
import sympy as sp

# name: (equation, {symbol: (description, unit, default)})
PHYSICS = {
    "Newton's second law": ("F = m*a", {"F": ("Net force", "N", 20.0), "m": ("Mass", "kg", 4.0), "a": ("Acceleration", "m/s²", 5.0)}),
    "Velocity–time (v = u + at)": ("v = u + a*t", {"v": ("Final velocity", "m/s", 20.0), "u": ("Initial velocity", "m/s", 0.0), "a": ("Acceleration", "m/s²", 4.0), "t": ("Time", "s", 5.0)}),
    "Displacement (s = ut + ½at²)": ("s = u*t + a*t**2/2", {"s": ("Displacement", "m", 50.0), "u": ("Initial velocity", "m/s", 0.0), "a": ("Acceleration", "m/s²", 4.0), "t": ("Time", "s", 5.0)}),
    "v² = u² + 2as": ("v**2 = u**2 + 2*a*s", {"v": ("Final velocity", "m/s", 20.0), "u": ("Initial velocity", "m/s", 0.0), "a": ("Acceleration", "m/s²", 4.0), "s": ("Displacement", "m", 50.0)}),
    "Momentum": ("p = m*v", {"p": ("Momentum", "kg·m/s", 30.0), "m": ("Mass", "kg", 3.0), "v": ("Velocity", "m/s", 10.0)}),
    "Weight": ("W = m*g", {"W": ("Weight", "N", 98.0), "m": ("Mass", "kg", 10.0), "g": ("Gravity", "m/s²", 9.8)}),
    "Gravitation (Newton)": ("F = G*m1*m2/r**2", {"F": ("Force", "N", 1.0), "m1": ("Mass 1", "kg", 5.97e24), "m2": ("Mass 2", "kg", 70.0), "r": ("Distance", "m", 6.371e6), "G": ("G", "N·m²/kg²", 6.674e-11)}),
    "Work": ("W = F*s", {"W": ("Work", "J", 100.0), "F": ("Force", "N", 20.0), "s": ("Distance", "m", 5.0)}),
    "Kinetic energy": ("KE = m*v**2/2", {"KE": ("Kinetic energy", "J", 100.0), "m": ("Mass", "kg", 2.0), "v": ("Speed", "m/s", 10.0)}),
    "Potential energy": ("PE = m*g*h", {"PE": ("Potential energy", "J", 100.0), "m": ("Mass", "kg", 2.0), "g": ("Gravity", "m/s²", 9.8), "h": ("Height", "m", 5.1)}),
    "Power": ("P = W/t", {"P": ("Power", "W", 50.0), "W": ("Work", "J", 500.0), "t": ("Time", "s", 10.0)}),
    "Ohm's law": ("V = I*R", {"V": ("Voltage", "V", 12.0), "I": ("Current", "A", 2.0), "R": ("Resistance", "Ω", 6.0)}),
    "Electric power": ("P = V*I", {"P": ("Power", "W", 24.0), "V": ("Voltage", "V", 12.0), "I": ("Current", "A", 2.0)}),
    "Resistance of a wire": ("R = rho*L/A", {"R": ("Resistance", "Ω", 1.0), "rho": ("Resistivity", "Ω·m", 1.7e-8), "L": ("Length", "m", 10.0), "A": ("Cross-section area", "m²", 1.7e-7)}),
    "Wave speed": ("v = f*lam", {"v": ("Wave speed", "m/s", 340.0), "f": ("Frequency", "Hz", 440.0), "lam": ("Wavelength", "m", 0.77)}),
    "Snell's law": ("n1*sin(theta1) = n2*sin(theta2)", {"n1": ("n₁", "", 1.0), "theta1": ("Incidence angle", "rad", 0.7), "n2": ("n₂", "", 1.5), "theta2": ("Refraction angle", "rad", 0.4)}),
    "Lens formula": ("1/f = 1/v - 1/u", {"f": ("Focal length", "cm", 10.0), "v": ("Image distance", "cm", 30.0), "u": ("Object distance (sign: negative)", "cm", -15.0)}),
    "Pendulum period": ("T = 2*pi*sqrt(L/g)", {"T": ("Period", "s", 2.0), "L": ("Length", "m", 1.0), "g": ("Gravity", "m/s²", 9.8)}),
    "Heat energy": ("Q = m*c*dT", {"Q": ("Heat", "J", 8400.0), "m": ("Mass", "kg", 0.5), "c": ("Specific heat", "J/kg°C", 4200.0), "dT": ("Temperature change", "°C", 4.0)}),
    "Ideal gas law": ("P*V = n*R*T", {"P": ("Pressure", "Pa", 101325.0), "V": ("Volume", "m³", 0.0245), "n": ("Moles", "mol", 1.0), "R": ("R", "J/mol·K", 8.314), "T": ("Temperature", "K", 298.0)}),
    "Photon energy": ("E = h*f", {"E": ("Energy", "J", 3.3e-19), "h": ("Planck's constant", "J·s", 6.626e-34), "f": ("Frequency", "Hz", 5e14)}),
    "Projectile range": ("R = u**2*sin(2*theta)/g", {"R": ("Range", "m", 40.8), "u": ("Launch speed", "m/s", 20.0), "theta": ("Angle", "rad", 0.785), "g": ("Gravity", "m/s²", 9.8)}),
}

CHEMISTRY = {
    "Moles from mass": ("n = m/M", {"n": ("Moles", "mol", 0.5), "m": ("Mass", "g", 9.0), "M": ("Molar mass", "g/mol", 18.0)}),
    "Molarity": ("C = n/V", {"C": ("Molarity", "mol/L", 0.5), "n": ("Moles", "mol", 0.25), "V": ("Volume", "L", 0.5)}),
    "Dilution (M₁V₁ = M₂V₂)": ("C1*V1 = C2*V2", {"C1": ("Initial conc.", "M", 2.0), "V1": ("Initial volume", "mL", 25.0), "C2": ("Final conc.", "M", 0.5), "V2": ("Final volume", "mL", 100.0)}),
    "pH": ("pH = -log(H, 10)", {"pH": ("pH", "", 3.0), "H": ("[H⁺]", "mol/L", 0.001)}),
    "Ideal gas law": ("P*V = n*R*T", {"P": ("Pressure", "kPa", 101.3), "V": ("Volume", "L", 24.4), "n": ("Moles", "mol", 1.0), "R": ("R", "L·kPa/mol·K", 8.314), "T": ("Temperature", "K", 298.0)}),
    "Boyle's law": ("P1*V1 = P2*V2", {"P1": ("P₁", "atm", 1.0), "V1": ("V₁", "L", 10.0), "P2": ("P₂", "atm", 2.0), "V2": ("V₂", "L", 5.0)}),
    "Charles's law": ("V1/T1 = V2/T2", {"V1": ("V₁", "L", 2.0), "T1": ("T₁", "K", 300.0), "V2": ("V₂", "L", 3.0), "T2": ("T₂", "K", 450.0)}),
    "Density": ("rho = m/V", {"rho": ("Density", "g/mL", 1.0), "m": ("Mass", "g", 50.0), "V": ("Volume", "mL", 50.0)}),
    "Percentage composition": ("pct = part/whole*100", {"pct": ("Percent", "%", 40.0), "part": ("Mass of part", "g", 12.0), "whole": ("Total mass", "g", 30.0)}),
    "Heat of reaction": ("Q = m*c*dT", {"Q": ("Heat", "J", 2090.0), "m": ("Mass of solution", "g", 100.0), "c": ("Specific heat", "J/g°C", 4.18), "dT": ("ΔT", "°C", 5.0)}),
}

MATH = {
    "Area of a circle": ("A = pi*r**2", {"A": ("Area", "cm²", 78.54), "r": ("Radius", "cm", 5.0)}),
    "Circumference": ("C = 2*pi*r", {"C": ("Circumference", "cm", 31.4), "r": ("Radius", "cm", 5.0)}),
    "Pythagoras": ("c**2 = a**2 + b**2", {"c": ("Hypotenuse", "cm", 5.0), "a": ("Side a", "cm", 3.0), "b": ("Side b", "cm", 4.0)}),
    "Area of a triangle": ("A = b*h/2", {"A": ("Area", "cm²", 12.0), "b": ("Base", "cm", 6.0), "h": ("Height", "cm", 4.0)}),
    "Volume of cylinder": ("V = pi*r**2*h", {"V": ("Volume", "cm³", 157.1), "r": ("Radius", "cm", 5.0), "h": ("Height", "cm", 2.0)}),
    "Volume of cone": ("V = pi*r**2*h/3", {"V": ("Volume", "cm³", 52.4), "r": ("Radius", "cm", 5.0), "h": ("Height", "cm", 2.0)}),
    "Volume of sphere": ("V = 4*pi*r**3/3", {"V": ("Volume", "cm³", 523.6), "r": ("Radius", "cm", 5.0)}),
    "Simple interest": ("SI = P*r*t/100", {"SI": ("Interest", "₹", 600.0), "P": ("Principal", "₹", 5000.0), "r": ("Rate %", "%", 6.0), "t": ("Time", "years", 2.0)}),
    "Distance formula": ("d = sqrt((x2-x1)**2 + (y2-y1)**2)", {"d": ("Distance", "", 5.0), "x1": ("x₁", "", 0.0), "y1": ("y₁", "", 0.0), "x2": ("x₂", "", 3.0), "y2": ("y₂", "", 4.0)}),
    "Slope": ("m = (y2-y1)/(x2-x1)", {"m": ("Slope", "", 2.0), "y2": ("y₂", "", 8.0), "y1": ("y₁", "", 2.0), "x2": ("x₂", "", 4.0), "x1": ("x₁", "", 1.0)}),
    "Arithmetic series sum": ("S = n*(2*a + (n-1)*d)/2", {"S": ("Sum", "", 55.0), "n": ("Terms", "", 10.0), "a": ("First term", "", 1.0), "d": ("Common difference", "", 1.0)}),
    "Probability": ("P = fav/total", {"P": ("Probability", "", 0.5), "fav": ("Favourable outcomes", "", 3.0), "total": ("Total outcomes", "", 6.0)}),
    "Compound interest": ("A = P*(1 + r/100)**n", {"A": ("Amount", "₹", 5618.0), "P": ("Principal", "₹", 5000.0), "r": ("Rate %", "%", 6.0), "n": ("Years", "", 2.0)}),
}

LIBS = {"physics": PHYSICS, "chemistry": CHEMISTRY, "math": MATH}


def solve(eq_str, target, known):
    """Return (steps, results list) solving `eq_str` for `target` with numeric `known` values."""
    lhs, rhs = eq_str.split("=", 1)
    names = {n: sp.Symbol(n, real=True) for n in set(list(known) + [target])}
    ld = dict(names, sin=sp.sin, cos=sp.cos, sqrt=sp.sqrt, pi=sp.pi, log=sp.log, tan=sp.tan)
    L, R = sp.sympify(lhs, locals=ld), sp.sympify(rhs, locals=ld)
    eq = sp.Eq(L, R)
    T = names[target]
    steps = [f"**Formula:** {eq_str.replace('**', '^').replace('*', '·')}"]
    sols = sp.solve(eq, T)
    if not sols:
        raise ValueError("Can't solve for that variable with this formula.")
    steps.append(f"**Rearrange for {target}:** " + " or ".join(f"{target} = {sp.sstr(s).replace('**', '^').replace('*', '·')}" for s in sols))
    sub = {names[k]: v for k, v in known.items() if k != target}
    steps.append("**Substitute:** " + ", ".join(f"{k} = {v:g}" for k, v in known.items() if k != target))
    out = []
    for s in sols:
        v = complex(sp.N(s.subs(sub)))
        if abs(v.imag) < 1e-9:
            if not any(abs(v.real - o) < 1e-9 * max(1, abs(o)) for o in out):
                out.append(float(v.real))
    if not out:
        raise ValueError("No real answer for these values — check your inputs.")
    # sanity check
    chk = [abs(sp.N((L - R).subs({**sub, T: o}))) for o in out]
    return steps, out, chk
