import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Imba Recommender",
  description: "Evidenzbasierte Gebrauchtwagen-Modellempfehlungen",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="de">
      <body>{children}</body>
    </html>
  );
}
