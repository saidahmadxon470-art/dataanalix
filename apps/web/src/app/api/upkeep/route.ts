import { passOn } from "@/lib/pass-on";

/** A scheduler calls this a few times a day (vercel.json). The API asks who calls. */
export const POST = (request: Request) => passOn(request, "/upkeep", "authorization", 65_536);
