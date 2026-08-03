"use client";

import * as React from "react";
import { motion } from "framer-motion";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { ArrowRight, GitBranch, Sparkles } from "lucide-react";
import { Logo, Wordmark } from "@/components/logo";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Spinner } from "@/components/ui/spinner";
import { useSession, demoSignIn } from "@/providers/session-provider";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
});

const signupSchema = loginSchema.extend({
  name: z.string().min(2, "Enter your name"),
  agree: z
    .boolean()
    .refine((v) => v, "You must accept the terms"),
});

type LoginValues = z.infer<typeof loginSchema>;
type SignupValues = z.infer<typeof signupSchema>;

interface AuthChildProps {
  authenticate: (values: { email: string; name?: string }) => Promise<void>;
  loading: boolean;
}

function AuthShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: (props: AuthChildProps) => React.ReactNode;
}) {
  const router = useRouter();
  const { signIn } = useSession();

  const [loading, setLoading] = React.useState(false);

  const authenticate = async (values: { email: string; name?: string }) => {
    setLoading(true);
    await new Promise((r) => setTimeout(r, 900));
    const user = demoSignIn(values.email);
    signIn(user);
    toast.success(`Welcome, ${user.name.split(" ")[0]}`);
    router.push("/dashboard");
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      {/* Brand panel */}
      <div className="relative hidden overflow-hidden border-r bg-sidebar lg:flex lg:flex-col">
        <div className="absolute -left-24 -top-24 size-96 rounded-full bg-primary/10 blur-3xl" />
        <div className="absolute bottom-0 right-0 size-[30rem] rounded-full bg-info/10 blur-3xl" />
        <div className="relative flex h-full flex-col p-10">
          <Link href="/" className="flex items-center gap-2.5">
            <Logo size={28} />
            <Wordmark className="text-base" />
          </Link>
          <div className="mt-auto">
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5 }}
            >
              <span className="inline-flex items-center gap-1.5 rounded-full border border-primary/20 bg-primary/5 px-3 py-1 text-xs font-medium text-primary">
                <Sparkles className="size-3.5" /> AI-native SDLC automation
              </span>
              <h1 className="mt-5 max-w-md text-3xl font-semibold leading-tight tracking-tight text-foreground">
                From idea to deployed product, with an autonomous engineering team.
              </h1>
              <p className="mt-4 max-w-md text-sm leading-relaxed text-muted-foreground">
                Describe your software project and watch agents plan requirements,
                design architecture, write code, run security scans, and ship — with
                your approval at every meaningful decision.
              </p>
            </motion.div>
            <div className="mt-10 flex gap-8">
              {[
                ["8", "autonomous agents"],
                ["16+", "workflow stages"],
                ["0", "hand-written code"],
              ].map(([n, label]) => (
                <div key={label}>
                  <p className="text-2xl font-semibold tracking-tight text-foreground">{n}</p>
                  <p className="text-xs text-muted-foreground">{label}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Form panel */}
      <div className="flex items-center justify-center px-6 py-12">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="w-full max-w-sm"
        >
          <Link href="/" className="mb-8 flex items-center gap-2 lg:hidden">
            <Logo size={26} />
            <Wordmark className="text-sm" />
          </Link>
          <h2 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h2>
          <p className="mt-1.5 text-sm text-muted-foreground">{subtitle}</p>
          {children({ authenticate, loading })}
          <div className="my-6 flex items-center gap-3">
            <Separator className="flex-1" />
            <span className="text-xs text-muted-foreground">or continue with</span>
            <Separator className="flex-1" />
          </div>
          <Button variant="outline" className="w-full" disabled>
            <GitBranch className="size-4" /> GitHub
          </Button>
        </motion.div>
      </div>
    </div>
  );
}

export function LoginPage() {
  return (
    <AuthShell title="Welcome back" subtitle="Sign in to continue your sessions.">
      {({ authenticate, loading }) => <LoginForm onAuthenticate={authenticate} loading={loading} />}
    </AuthShell>
  );
}

export function SignupPage() {
  return (
    <AuthShell title="Create your account" subtitle="Start building your first project in minutes.">
      {({ authenticate, loading }) => <SignupForm onAuthenticate={authenticate} loading={loading} />}
    </AuthShell>
  );
}

function LoginForm({
  onAuthenticate,
  loading,
}: {
  onAuthenticate: (v: LoginValues) => void;
  loading: boolean;
}) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });

  return (
    <form onSubmit={handleSubmit(onAuthenticate)} className="mt-8 space-y-4">
      <div className="space-y-1.5">
        <Label htmlFor="email">Email</Label>
        <Input id="email" type="email" placeholder="you@company.com" autoComplete="email" {...register("email")} />
        {errors.email && <p className="text-xs text-destructive">{errors.email.message}</p>}
      </div>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <Label htmlFor="password">Password</Label>
          <button type="button" className="text-xs font-medium text-primary hover:underline">
            Forgot?
          </button>
        </div>
        <Input id="password" type="password" placeholder="••••••••" autoComplete="current-password" {...register("password")} />
        {errors.password && <p className="text-xs text-destructive">{errors.password.message}</p>}
      </div>
      <Button type="submit" className="w-full" disabled={loading}>
        {loading ? <Spinner className="size-4" /> : <ArrowRight className="size-4" />}
        {loading ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}

function SignupForm({
  onAuthenticate,
  loading,
}: {
  onAuthenticate: (v: SignupValues) => void;
  loading: boolean;
}) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<SignupValues>({ resolver: zodResolver(signupSchema) });

  return (
    <form onSubmit={handleSubmit(onAuthenticate)} className="mt-8 space-y-4">
      <div className="space-y-1.5">
        <Label htmlFor="name">Full name</Label>
        <Input id="name" placeholder="Alex Morgan" autoComplete="name" {...register("name")} />
        {errors.name && <p className="text-xs text-destructive">{errors.name.message}</p>}
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="email">Work email</Label>
        <Input id="email" type="email" placeholder="you@company.com" autoComplete="email" {...register("email")} />
        {errors.email && <p className="text-xs text-destructive">{errors.email.message}</p>}
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="password">Password</Label>
        <Input id="password" type="password" placeholder="8+ characters" autoComplete="new-password" {...register("password")} />
        {errors.password && <p className="text-xs text-destructive">{errors.password.message}</p>}
      </div>
      <label className="flex items-start gap-2 text-sm text-muted-foreground">
        <input type="checkbox" className="mt-0.5 size-4 accent-primary" {...register("agree")} />
        <span>
          I agree to the <span className="text-primary hover:underline">Terms</span> and{" "}
          <span className="text-primary hover:underline">Privacy Policy</span>.
        </span>
      </label>
      {errors.agree && <p className="text-xs text-destructive">{errors.agree.message}</p>}
      <Button type="submit" className="w-full" disabled={loading}>
        {loading ? <Spinner className="size-4" /> : <ArrowRight className="size-4" />}
        {loading ? "Creating account…" : "Create account"}
      </Button>
    </form>
  );
}
