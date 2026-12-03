import { redirect } from "next/navigation";

export default function ApprovalPage() {
  redirect("/opportunities?state=APPROVAL_PENDING");
}
