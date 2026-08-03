import Link from "next/link";
import { SignupPage } from "@/components/auth/auth-shell";

export const metadata = { title: "Create account · VelaFlow" };

export default function Page() {
  return (
    <>
      <SignupPage />
      <p className="absolute bottom-6 left-1/2 -translate-x-1/2 text-xs text-muted-foreground">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-primary hover:underline">
          Sign in
        </Link>
      </p>
    </>
  );
}
