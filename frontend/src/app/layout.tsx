import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CitationRAG — Local Multi-Document Research Assistant",
  description:
    "Hybrid vector + BM25 search, LangGraph self-reflection verification, and side-by-side PDF citation highlighting.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased selection:bg-amber-200 selection:text-slate-900">
        {children}
      </body>
    </html>
  );
}
