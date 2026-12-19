import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MILAP — Har Zaroorat Ka Sahi Saathi",
  description: "Meerut ke local professionals ko aasani se dhoondhein aur seedha contact karein.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="hi"><body>{children}</body></html>;
}
