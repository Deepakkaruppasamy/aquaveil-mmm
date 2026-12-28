import "react";
declare module "react" {
  interface CSSProperties { [name: `--${string}`]: string | number | undefined }   // our own CSS variables, such as --ground
}
