import Link from "next/link";
import { LoginPage } from "@/components/auth/auth-shell";

export const metadata = { title: "Sign in · VelaFlow" };

export default function Page() {
  return (
    <>
      <LoginPage />
      <p className="absolute bottom-6 left-1/2 -translate-x-1/2 text-xs text-muted-foreground">
        New to VelaFlow?{" "}
        <Link href="/signup" className="font-medium text-primary hover:underline">
          Create an account
        </Link>
      </p>
    </>
  );
}
