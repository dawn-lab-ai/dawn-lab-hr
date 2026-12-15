import type { Control, FieldValues, Path } from "react-hook-form"

import {
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

export const UNSPECIFIED = "__unspecified__"
export const NO_SUPERVISOR = "__no_supervisor__"
export const UNASSIGNED = "__unassigned__"

export type EmployeeSelectOption = {
  value: string
  label: string
  disabled?: boolean
}

export function EmployeeFormSelect<TFieldValues extends FieldValues>({
  control,
  name,
  label,
  placeholder,
  testId,
  options,
  required = false,
  disabled = false,
  onValueChange,
}: {
  control: Control<TFieldValues>
  name: Path<TFieldValues>
  label: string
  placeholder: string
  testId: string
  options: EmployeeSelectOption[]
  required?: boolean
  disabled?: boolean
  onValueChange?: (value: string) => void
}) {
  return (
    <FormField
      control={control}
      name={name}
      render={({ field }) => (
        <FormItem>
          <FormLabel>
            {label} {required && <span className="text-destructive">*</span>}
          </FormLabel>
          <Select
            value={field.value}
            onValueChange={(value) => {
              field.onChange(value)
              onValueChange?.(value)
            }}
            disabled={disabled}
          >
            <FormControl>
              <SelectTrigger
                className="w-full"
                aria-label={label}
                data-testid={testId}
              >
                <SelectValue placeholder={placeholder} />
              </SelectTrigger>
            </FormControl>
            <SelectContent>
              {options.map((option) => (
                <SelectItem
                  key={option.value}
                  value={option.value}
                  disabled={option.disabled}
                >
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <FormMessage />
        </FormItem>
      )}
    />
  )
}
