import { redirect } from "next/navigation";

// There is no public home page. Invitations live at /w/[slug] and /g/[token].
export default function Home() {
  redirect("/admin");
}
