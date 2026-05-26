"use client";

import React from "react";
import { usePathname, useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { useAuth } from "@/lib/use-auth";

const HIDE_ON = ["/login"];

export function UserMenu() {
  const { user, logout, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  if (loading) return null;
  if (!user) return null;
  if (HIDE_ON.includes(pathname)) return null;

  function handleLogout() {
    logout();
    router.replace("/login");
  }

  return (
    <div className="fixed top-3 right-3 z-30 inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white/90 px-2 py-1 text-xs shadow-sm backdrop-blur">
      <div className="px-2 leading-tight">
        <div className="font-semibold text-slate-800">{user.name}</div>
        <div className="text-[10px] uppercase tracking-wide text-slate-500">
          {user.role}
        </div>
      </div>
      <button
        type="button"
        onClick={handleLogout}
        aria-label="Sign out"
        title="Sign out"
        className="rounded-full p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
      >
        <LogOut className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
