import { z } from 'zod';

import {
  paymentAuthorizationSchema,
  paymentResultSchema,
  quoteSchema,
} from '~/components/threads/messages/aitp/schema/payments';

export async function GET() {
  return Response.json(z.toJSONSchema(z.union([paymentAuthorizationSchema, paymentResultSchema, quoteSchema]), { target: 'draft-2020-12' }));
}
