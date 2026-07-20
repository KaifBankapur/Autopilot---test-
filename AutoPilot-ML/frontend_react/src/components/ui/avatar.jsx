import { Avatar as HeroAvatar } from "@heroui/react";

export function Avatar({ alt, src, fallback, className }) {
  return (
    <HeroAvatar className={className}>
      {src && <HeroAvatar.Image alt={alt} src={src} />}
      <HeroAvatar.Fallback>{fallback}</HeroAvatar.Fallback>
    </HeroAvatar>
  );
}
