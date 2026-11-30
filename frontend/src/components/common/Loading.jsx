import { LoaderCircle } from "lucide-react";

export default function Loading() {
  return (
    <div className="flex items-center justify-center gap-3 p-10">
      <LoaderCircle className="animate-spin text-blue-500" />

      <span>Loading...</span>
    </div>
  );
}