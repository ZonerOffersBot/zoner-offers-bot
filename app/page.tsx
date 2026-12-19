"use client";

import { useEffect, useMemo, useState } from "react";
import { createClient, isSupabaseConfigured } from "@/lib/supabase";
import type { Provider } from "@/lib/types";

const categories = [
  ["💡", "Electrician"], ["🔧", "Plumber"], ["❄️", "AC Repair"], ["🪚", "Carpenter"],
  ["🖌️", "Painter"], ["🧹", "Home Cleaning"], ["💻", "Computer Repair"], ["📚", "Tutor"],
  ["🚗", "Mechanic"], ["🌿", "Gardening"], ["🧰", "Appliance Repair"], ["📦", "Packers & Movers"]
];

export default function Home() {
  const [service, setService] = useState("");
  const [area, setArea] = useState("");
  const [providers, setProviders] = useState<Provider[]>([]);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [showAuth, setShowAuth] = useState<"customer" | "provider" | "login" | null>(null);

  const configured = isSupabaseConfigured();

  async function search() {
    if (!configured) { setNotice("Website ka database abhi connect nahi hua. Setup ke baad live professional search chalega."); return; }
    setLoading(true); setNotice("");
    const supabase = createClient();
    let q = supabase.from("provider_profiles").select("id, display_name, business_name, locality, city, bio, years_experience, is_verified, phone_public, whatsapp_public, average_rating, review_count, provider_services(service_name, category_name)").eq("is_active", true).limit(40);
    if (area.trim()) q = q.or(`locality.ilike.%${area.trim()}%,city.ilike.%${area.trim()}%`);
    if (service.trim()) q = q.ilike("provider_services.service_name", `%${service.trim()}%`);
    const { data, error } = await q.order("is_verified", { ascending: false });
    if (error) setNotice("Search abhi complete nahi hua: " + error.message);
    else setProviders((data ?? []) as unknown as Provider[]);
    setLoading(false);
  }

  useEffect(() => { if (configured) void search(); }, [configured]);

  return <main>
    <header className="topbar"><a className="brand" href="/">MILAP<span>Har Zaroorat Ka Sahi Saathi</span></a>
      <nav><a href="#services">Services</a><a href="#how">Kaise kaam karta hai</a><button className="textButton" onClick={() => setShowAuth("login")}>Login</button><button className="primary small" onClick={() => setShowAuth("provider")}>Provider banein</button></nav>
    </header>
    <section className="hero">
      <div className="heroContent"><span className="eyebrow">Meerut se shuruaat</span>
        <h1>Apne aas-paas sahi professional dhoondhein.</h1>
        <p>Ghar aur rozmarra ke kaam ke liye local professionals ko search karein aur seedha contact karein.</p>
        <div className="searchPanel">
          <label><span>Kaunsi service chahiye?</span><input value={service} onChange={e => setService(e.target.value)} onKeyDown={e => e.key === "Enter" && search()} placeholder="Jaise plumber, electrician" /></label>
          <label><span>Aapka area ya PIN code</span><input value={area} onChange={e => setArea(e.target.value)} onKeyDown={e => e.key === "Enter" && search()} placeholder="Jaise Shastri Nagar" /></label>
          <button className="primary" onClick={search} disabled={loading}>{loading ? "Searching..." : "Search karein"}</button>
        </div>
        <small className="locationNote">Apni personal location share karna zaroori nahi hai.</small>
      </div>
    </section>
    <section id="services" className="section">
      <div className="sectionTitle"><div><h2>Popular services</h2><p>Apni zaroorat ki service chunein.</p></div></div>
      <div className="categoryGrid">{categories.map(([icon, name]) => <button className="category" key={name} onClick={() => {setService(name); document.querySelector(".hero")?.scrollIntoView({behavior:"smooth"});}}><span>{icon}</span><strong>{name}</strong></button>)}</div>
    </section>
    <section className="results section">
      <div className="sectionTitle"><div><h2>Local professionals</h2><p>Search ke hisaab se profiles yahan dikhenge.</p></div></div>
      {!configured && <div className="emptyState"><strong>Website setup chal raha hai</strong><p>Live listings, login aur registration database connect karne ke baad activate honge.</p></div>}
      {notice && <div className="notice">{notice}</div>}
      {configured && !loading && providers.length === 0 && <div className="emptyState"><strong>Abhi koi matching listing nahi mili.</strong><p>Service ya area badal kar dobara search karein.</p></div>}
      <div className="providerGrid">{providers.map(p => <article className="providerCard" key={p.id}><div className="avatar">{(p.business_name || p.display_name || "P").slice(0,1).toUpperCase()}</div><div className="providerInfo"><div className="nameRow"><h3>{p.business_name || p.display_name}</h3>{p.is_verified && <span className="verified">✓ Verified</span>}</div><p>{p.locality || ""}{p.city ? ", " + p.city : ""}</p><p>{p.years_experience ? p.years_experience + " saal experience" : "Experience details not added"}</p><p className="rating">★ {p.average_rating ?? "New"} {p.review_count ? "("+p.review_count+" reviews)" : ""}</p><div className="cardActions">{p.phone_public && <a className="outline" href={"tel:"+p.phone_public}>Call</a>}{p.whatsapp_public && <a className="outline" href={"https://wa.me/"+p.whatsapp_public.replace(/\D/g,"")}>WhatsApp</a>}</div></div></article>)}</div>
    </section>
    <section id="how" className="section how"><h2>MILAP kaise kaam karta hai?</h2><div className="steps"><article><b>1</b><h3>Search karein</h3><p>Service aur locality ke hisaab se professionals dhoondhein.</p></article><article><b>2</b><h3>Profile dekhein</h3><p>Experience, services, photos aur verification status check karein.</p></article><article><b>3</b><h3>Seedha contact karein</h3><p>Call, WhatsApp ya chat se professional se baat karein.</p></article></div></section>
    <section className="join"><div><h2>Kya aap service provide karte hain?</h2><p>MILAP par apni listing banayein aur local customers tak pahunchein.</p></div><button className="primary" onClick={() => setShowAuth("provider")}>Provider registration</button></section>
    <footer><a className="brand" href="/">MILAP<span>Har Zaroorat Ka Sahi Saathi</span></a><p>MILAP professionals ko dhoondhne aur contact karne ka platform hai. Kaam, fees, material aur payment customer aur provider seedhe tay karte hain.</p><small>© {new Date().getFullYear()} MILAP · Meerut</small></footer>
    {showAuth && <AuthModal mode={showAuth} close={() => setShowAuth(null)} />}
  </main>;
}

function AuthModal({mode, close}:{mode:"customer"|"provider"|"login";close:()=>void}) {
  const [role,setRole] = useState<"customer"|"provider">(mode === "provider" ? "provider" : "customer");
  const [login,setLogin] = useState(mode === "login");
  const [name,setName] = useState(""); const [email,setEmail] = useState(""); const [password,setPassword] = useState("");
  const [city,setCity] = useState("Meerut"); const [locality,setLocality] = useState("");
  const [message,setMessage] = useState(""); const [busy,setBusy] = useState(false);
  async function submit(e:React.FormEvent) {
    e.preventDefault(); setBusy(true); setMessage("");
    if (!isSupabaseConfigured()) {setMessage("Authentication activate karne ke liye Supabase setup abhi baaki hai.");setBusy(false);return;}
    const supabase = createClient();
    if (login) {
      const {data,error} = await supabase.auth.signInWithPassword({email,password});
      if (error) setMessage(error.message);
      else {
        const {data:profile} = await supabase.from("profiles").select("role").eq("id",data.user.id).single();
        if (profile?.role !== role) { await supabase.auth.signOut(); setMessage("Is login page ke liye sahi account type select karein."); }
        else {setMessage("Login successful. Aapka account connect ho gaya.");}
      }
    } else {
      const {error} = await supabase.auth.signUp({email,password,options:{data:{full_name:name,role,city,locality}}});
      setMessage(error ? error.message : "Signup request ho gayi. Email verification link check karein.");
    }
    setBusy(false);
  }
  return <div className="modalBackdrop" onMouseDown={e=>e.target===e.currentTarget&&close()}><section className="modal"><button className="close" onClick={close} aria-label="Close">×</button><h2>{login?"MILAP login":"MILAP par account banayein"}</h2><p className="muted">Customer aur Provider ke accounts alag hain.</p>
    <div className="roleTabs"><button className={role==="customer"?"selected":""} onClick={()=>setRole("customer")}>Customer</button><button className={role==="provider"?"selected":""} onClick={()=>setRole("provider")}>Service Provider</button></div>
    <form onSubmit={submit}>{!login&&<><label>Poora naam<input required value={name} onChange={e=>setName(e.target.value)} /></label><label>City<input required value={city} onChange={e=>setCity(e.target.value)} /></label><label>Locality<input value={locality} onChange={e=>setLocality(e.target.value)} placeholder="Aapka area" /></label></>}
      <label>Email<input type="email" required value={email} onChange={e=>setEmail(e.target.value)} /></label><label>Password<input type="password" minLength={8} required value={password} onChange={e=>setPassword(e.target.value)} /></label><button className="primary full" disabled={busy}>{busy?"Please wait...":login?"Login":"Create account"}</button></form>
    {message&&<p className="formMessage">{message}</p>}<button className="switchMode" onClick={()=>{setLogin(!login);setMessage("");}}>{login?"Naya account banayein":"Pehle se account hai? Login karein"}</button>
  </section></div>;
}
