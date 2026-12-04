import type { Metadata } from "next";
import { Outfit, Geist_Mono } from "next/font/google";
import { Toaster } from "sonner";
import "./globals.css";

const outfit = Outfit({ variable: "--font-outfit", subsets: ["latin"] });
const mono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "CareIntake AI — Voice Patient Registration",
  description: "Voice AI patient intake: natural phone registration, validated records, live operations dashboard.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${outfit.variable} ${mono.variable} font-sans antialiased`}>
        {children}
        <Toaster position="bottom-right" toastOptions={{ style: { fontFamily: "var(--font-outfit)", borderRadius: 14 } }} />
      </body>
    </html>
  );
}
