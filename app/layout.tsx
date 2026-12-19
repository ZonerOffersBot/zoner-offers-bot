import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title:"KAAM SANGAM — Har Zaroorat, Ek Jagah", description:"Meerut ke local professionals ko dhoondhein, unki profile dekhein aur seedha contact karein. Free local services discovery platform.", applicationName:"KAAM SANGAM" };
export default function RootLayout({children}:{children:React.ReactNode}) { return <html lang="hi"><body>{children}</body></html>; }
