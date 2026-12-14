import { useState } from "react";
import { ArrowUpRight, CircuitBoard, Github } from "lucide-react";

export function CardCover({ src, seed, alt, repositoryUrl }: { alt: string; src?: string | null | undefined; seed: string; repositoryUrl?: string | undefined }) {
  const [failed, setFailed] = useState("");
  return (
    <div
      className="card-cover"
      style={{ color: `hsl(${150 + ((seed.charCodeAt(0) * seed.length) % 100)} 32% 62%)` }}
    >
      <CircuitBoard aria-hidden="true" />
      {src && src !== failed && (
        <img src={src} alt={alt} loading="lazy" onError={() => setFailed(src)} />
      )}
      {repositoryUrl && (
        <a className="cover-repo" href={repositoryUrl} target="_blank" rel="noreferrer">
          <Github aria-hidden="true" /> GitHub <ArrowUpRight aria-hidden="true" />
        </a>
      )}
    </div>
  );
}
