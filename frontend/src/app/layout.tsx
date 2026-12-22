import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { HealthProvider } from "@/components/health/health-provider";
import { AppShell } from "@/components/layout/app-shell";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "Nexora — Enterprise Business Intelligence (Prototype)",
    template: "%s | Nexora",
  },
  description:
    "AI-powered SME business intelligence prototype running on synthetic Bluebird Stationers data.",
};

// Apply saved theme before paint to prevent a light/dark flash on reload.
const themeInitScript = `
(function() {
  try {
    var saved = window.localStorage.getItem('nexora-theme');
    if (saved === 'dark') document.documentElement.classList.add('dark');
  } catch (e) {}
})();
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={inter.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body className="font-sans">
        <HealthProvider>
          <AppShell>{children}</AppShell>
        </HealthProvider>
      </body>
    </html>
  );
}
