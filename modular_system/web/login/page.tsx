"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";

const API_BASE = "http://localhost:8000";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setIsSubmitting(true);
    setError(null);

    try {
      const res = await fetch(`${API_BASE}/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({ detail: "Login failed" }));
        throw new Error(
          typeof data.detail === "string" ? data.detail : `Login failed (${res.status})`
        );
      }

      const data = (await res.json()) as Record<string, unknown>;

      // Unified storage keys
      if (typeof data.access_token === "string") {
        localStorage.setItem("token", data.access_token);
      }

      const userObj = {
        email: data.user_email,
        role: data.user_role,
        department: data.department
      };
      localStorage.setItem("user", JSON.stringify(userObj));

      router.replace("/");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Login failed.");
    } finally {
      setIsSubmitting(false);
    }
  }

  const goToSignup = () => router.push("/signup");

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-6">
      <Card className="w-full max-w-md shadow-lg shadow-slate-900/5">
        <CardHeader>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-sm font-semibold text-white shadow-sm">
              S
            </div>
            <div>
              <p className="text-lg font-semibold text-slate-900">SynapseOS</p>
              <p className="text-sm text-slate-500">
                Enterprise knowledge search
              </p>
            </div>
          </div>
        </CardHeader>

        <CardContent>
          <form onSubmit={onSubmit} className="space-y-5">
            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@synapseos.com"
                required
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                required
              />
            </div>

            {error && (
              <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <Button type="submit" className="w-full bg-slate-900 text-white hover:bg-slate-800" disabled={isSubmitting}>
              {isSubmitting ? "Signing in..." : "Login"}
            </Button>

            <div className="text-center text-sm text-slate-500">
              New here?{" "}
              <button
                type="button"
                onClick={goToSignup}
                className="font-semibold text-slate-900 hover:underline"
              >
                Create a contributor account
              </button>
            </div>

            <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <p className="text-xs font-medium text-slate-600 mb-1">Demo Credentials:</p>
              <p className="text-xs text-slate-500">Admin: admin@synapseos.com / admin123</p>
              <p className="text-xs text-slate-500">Employee: employee@synapseos.com / employee123</p>
            </div>
          </form>
        </CardContent>
      </Card>
    </main>
  );
}
