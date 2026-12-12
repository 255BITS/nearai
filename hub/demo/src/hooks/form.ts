import { zodResolver } from '@hookform/resolvers/zod';
import {
  type Path,
  type PathValue,
  useForm,
  type UseFormReturn,
} from 'react-hook-form';
import { type z } from 'zod';

export type UseZodFormParams<Schema extends z.ZodObject> = Parameters<
  typeof useForm<z.input<Schema>, unknown, z.output<Schema>>
>[0];

export function useZodForm<Schema extends z.ZodObject>(
  schema: Schema & z.ZodType<z.output<Schema>, z.input<Schema>>,
  props?: UseZodFormParams<Schema>,
) {
  return useForm<z.input<Schema>, unknown, z.output<Schema>>({
    ...props,
    resolver: zodResolver<z.input<Schema>, unknown, z.output<Schema>>(schema),
  });
}

export type ZodSubmitHandler<Schema extends z.ZodObject> = Parameters<
  ReturnType<typeof useZodForm<Schema>>['handleSubmit']
>[0];

export function updateFields<Schema extends z.ZodObject>(
  form: UseFormReturn<z.infer<Schema>>,
  schema: Schema & z.ZodType<z.output<Schema>, z.input<Schema>>,
  fieldsToUpdate: Partial<z.infer<Schema>>,
) {
  if (fieldsToUpdate && Object.keys(fieldsToUpdate).length > 0) {
    for (const [key, value] of Object.entries(fieldsToUpdate)) {
      if (key in schema.shape && !!value) {
        form.setValue(
          key as Path<z.infer<Schema>>,
          value as PathValue<z.infer<Schema>, Path<z.infer<Schema>>>,
        );
      }
    }
  }
}
