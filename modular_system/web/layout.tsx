import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SynapseOS Search",
  description: "Upgraded Glean-like multi-agent RAG search for enterprises."
};

export default function RootLayout({
  children
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-white text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}

