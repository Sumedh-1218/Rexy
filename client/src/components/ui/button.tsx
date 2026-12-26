import {forwardRef,type ButtonHTMLAttributes} from 'react'
import {Slot} from '@radix-ui/react-slot'
import {cva,type VariantProps} from 'class-variance-authority'
import {twMerge} from 'tailwind-merge'
import {clsx} from 'clsx'

const styles=cva('inline-flex shrink-0 items-center justify-center gap-2 rounded-xl font-medium transition-colors disabled:opacity-50 disabled:pointer-events-none',{
  variants:{variant:{default:'primary px-4 h-10',outline:'outlined px-3 h-10',icon:'tool w-9 h-9'}},
  defaultVariants:{variant:'default'}
})
type Props=ButtonHTMLAttributes<HTMLButtonElement>&VariantProps<typeof styles>&{asChild?:boolean}
export const Button=forwardRef<HTMLButtonElement,Props>(({asChild,variant,className,...props},ref)=>{
  const Tag=asChild?Slot:'button'
  return <Tag ref={ref} className={twMerge(clsx(styles({variant}),className))} {...props}/>
})
Button.displayName='Button'
