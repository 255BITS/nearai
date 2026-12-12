import { z } from 'zod';

import {
  decisionSchema,
  requestDecisionSchema,
} from '~/components/threads/messages/aitp/schema/decisions';

export async function GET() {
  return Response.json(z.toJSONSchema(z.union([decisionSchema, requestDecisionSchema]), { target: 'draft-2020-12' }));
}
