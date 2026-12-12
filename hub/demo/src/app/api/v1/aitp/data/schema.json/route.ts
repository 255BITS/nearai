import { z } from 'zod';

import {
  dataSchema,
  requestDataSchema,
} from '~/components/threads/messages/aitp/schema/data';

export async function GET() {
  return Response.json(z.toJSONSchema(z.union([dataSchema, requestDataSchema]), { target: 'draft-2020-12' }));
}
