import type { Metadata } from "next"
import { Inter } from "next/font/google"
import "./globals.css"
import { FloatingCopilot } from "@/components/floating-copilot"
import { UserMenu } from "@/components/user-menu"

const inter = Inter({ subsets: ["latin"] })

export const metadata: Metadata = {
  title: "DClaw Warehouse",
  description: "AI-powered warehouse operations",
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <UserMenu />
        {children}
        <FloatingCopilot />
      </body>
    </html>
  )
}
